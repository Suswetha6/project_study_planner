from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime, date, timedelta
import psycopg2
from psycopg2.extras import RealDictCursor
import os
from dotenv import load_dotenv

# Load environment variables from .env (if present)
load_dotenv()

app = FastAPI()

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Database connection
def get_db():
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        database=os.getenv("DB_NAME", "study_planner"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        cursor_factory=RealDictCursor
    )

# Models
class Subject(BaseModel):
    name: str
    topics: List[str]
    deadline: date

class SubjectResponse(BaseModel):
    id: int
    name: str
    topics: List[str]
    deadline: date

class DailyTask(BaseModel):
    id: int
    subject_id: int
    subject_name: str
    topic: str
    scheduled_date: date
    completed: bool
    missed: bool

class TaskUpdate(BaseModel):
    completed: Optional[bool] = None
    missed: Optional[bool] = None

# Initialize database
@app.on_event("startup")
async def startup():
    conn = get_db()
    cur = conn.cursor()
    
    cur.execute("""
        CREATE TABLE IF NOT EXISTS subjects (
            id SERIAL PRIMARY KEY,
            name VARCHAR(255) NOT NULL,
            topics TEXT[] NOT NULL,
            deadline DATE NOT NULL
        )
    """)
    
    cur.execute("""
        CREATE TABLE IF NOT EXISTS daily_tasks (
            id SERIAL PRIMARY KEY,
            subject_id INTEGER REFERENCES subjects(id) ON DELETE CASCADE,
            topic VARCHAR(255) NOT NULL,
            scheduled_date DATE NOT NULL,
            completed BOOLEAN DEFAULT FALSE,
            missed BOOLEAN DEFAULT FALSE
        )
    """)
    
    conn.commit()
    cur.close()
    conn.close()

# Endpoints
@app.post("/subjects")
async def create_subject(subject: Subject):
    conn = get_db()
    cur = conn.cursor()
    
    cur.execute(
        "INSERT INTO subjects (name, topics, deadline) VALUES (%s, %s, %s) RETURNING id",
        (subject.name, subject.topics, subject.deadline)
    )
    subject_id = cur.fetchone()['id']
    
    conn.commit()
    cur.close()
    conn.close()
    
    return {"id": subject_id, **subject.dict()}

@app.get("/subjects", response_model=List[SubjectResponse])
async def get_subjects():
    conn = get_db()
    cur = conn.cursor()
    
    cur.execute("SELECT * FROM subjects ORDER BY deadline")
    subjects = cur.fetchall()
    
    cur.close()
    conn.close()
    
    return subjects

@app.post("/generate-plan")
async def generate_plan():
    conn = get_db()
    cur = conn.cursor()
    
    # Clear existing tasks
    cur.execute("DELETE FROM daily_tasks")
    
    # Get all subjects
    cur.execute("SELECT * FROM subjects ORDER BY deadline")
    subjects = cur.fetchall()
    
    if not subjects:
        conn.commit()
        cur.close()
        conn.close()
        raise HTTPException(status_code=400, detail="No subjects found")
    
    today = date.today()
    
    for subject in subjects:
        deadline = subject['deadline']
        topics = subject['topics']
        
        if deadline < today:
            continue
        
        days_remaining = (deadline - today).days + 1
        
        if days_remaining <= 0 or len(topics) == 0:
            continue
        
        # Distribute topics evenly across available days
        topics_per_day = max(1, len(topics) // days_remaining)
        if len(topics) % days_remaining != 0:
            topics_per_day += 1
        
        current_date = today
        topic_index = 0
        
        while topic_index < len(topics) and current_date <= deadline:
            topics_for_day = min(topics_per_day, len(topics) - topic_index)
            
            for i in range(topics_for_day):
                if topic_index < len(topics):
                    cur.execute(
                        "INSERT INTO daily_tasks (subject_id, topic, scheduled_date) VALUES (%s, %s, %s)",
                        (subject['id'], topics[topic_index], current_date)
                    )
                    topic_index += 1
            
            current_date += timedelta(days=1)
    
    conn.commit()
    cur.close()
    conn.close()
    
    return {"message": "Plan generated successfully"}

@app.get("/tasks", response_model=List[DailyTask])
async def get_tasks(date_filter: Optional[str] = None):
    conn = get_db()
    cur = conn.cursor()
    
    if date_filter:
        cur.execute("""
            SELECT dt.*, s.name as subject_name 
            FROM daily_tasks dt 
            JOIN subjects s ON dt.subject_id = s.id 
            WHERE scheduled_date = %s
            ORDER BY scheduled_date, subject_name
        """, (date_filter,))
    else:
        cur.execute("""
            SELECT dt.*, s.name as subject_name 
            FROM daily_tasks dt 
            JOIN subjects s ON dt.subject_id = s.id 
            ORDER BY scheduled_date, subject_name
        """)
    
    tasks = cur.fetchall()
    
    cur.close()
    conn.close()
    
    return tasks

@app.patch("/tasks/{task_id}")
async def update_task(task_id: int, update: TaskUpdate):
    conn = get_db()
    cur = conn.cursor()
    
    # Get current task
    cur.execute("SELECT * FROM daily_tasks WHERE id = %s", (task_id,))
    task = cur.fetchone()
    
    if not task:
        cur.close()
        conn.close()
        raise HTTPException(status_code=404, detail="Task not found")
    
    # Update task
    if update.completed is not None:
        cur.execute("UPDATE daily_tasks SET completed = %s WHERE id = %s", (update.completed, task_id))
    
    if update.missed is not None and update.missed:
        # Mark as missed and reschedule
        cur.execute("UPDATE daily_tasks SET missed = %s WHERE id = %s", (True, task_id))
        
        # Find next available day
        cur.execute("""
            SELECT MAX(scheduled_date) as last_date 
            FROM daily_tasks 
            WHERE subject_id = %s
        """, (task['subject_id'],))
        
        result = cur.fetchone()
        last_date = result['last_date'] if result['last_date'] else date.today()
        next_date = last_date + timedelta(days=1)
        
        # Create new task for next day
        cur.execute("""
            INSERT INTO daily_tasks (subject_id, topic, scheduled_date, completed, missed)
            VALUES (%s, %s, %s, FALSE, FALSE)
        """, (task['subject_id'], task['topic'], next_date))
    
    conn.commit()
    cur.close()
    conn.close()
    
    return {"message": "Task updated successfully"}

@app.delete("/subjects/{subject_id}")
async def delete_subject(subject_id: int):
    conn = get_db()
    cur = conn.cursor()
    
    cur.execute("DELETE FROM subjects WHERE id = %s", (subject_id,))
    
    conn.commit()
    cur.close()
    conn.close()
    
    return {"message": "Subject deleted"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)