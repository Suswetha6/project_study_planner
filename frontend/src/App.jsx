import { useState, useEffect } from 'react';

const API_URL = 'http://localhost:8000';

function App() {
  const [subjects, setSubjects] = useState([]);
  const [tasks, setTasks] = useState([]);
  const [showAddSubject, setShowAddSubject] = useState(false);
  const [newSubject, setNewSubject] = useState({
    name: '',
    topics: '',
    deadline: ''
  });
  const [selectedDate, setSelectedDate] = useState('');

  useEffect(() => {
    fetchSubjects();
  }, []);

  const fetchSubjects = async () => {
    const response = await fetch(`${API_URL}/subjects`);
    const data = await response.json();
    setSubjects(data);
  };

  const fetchTasks = async (date = null) => {
    const url = date ? `${API_URL}/tasks?date_filter=${date}` : `${API_URL}/tasks`;
    const response = await fetch(url);
    const data = await response.json();
    setTasks(data);
  };

  const addSubject = async (e) => {
    e.preventDefault();
    
    const topicsArray = newSubject.topics.split(',').map(t => t.trim()).filter(t => t);
    
    await fetch(`${API_URL}/subjects`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        name: newSubject.name,
        topics: topicsArray,
        deadline: newSubject.deadline
      })
    });

    setNewSubject({ name: '', topics: '', deadline: '' });
    setShowAddSubject(false);
    fetchSubjects();
  };

  const generatePlan = async () => {
    await fetch(`${API_URL}/generate-plan`, { method: 'POST' });
    fetchTasks();
  };

  const updateTask = async (taskId, updates) => {
    await fetch(`${API_URL}/tasks/${taskId}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(updates)
    });
    fetchTasks(selectedDate);
  };

  const deleteSubject = async (subjectId) => {
    await fetch(`${API_URL}/subjects/${subjectId}`, { method: 'DELETE' });
    fetchSubjects();
  };

  const groupTasksByDate = () => {
    const grouped = {};
    tasks.forEach(task => {
      if (!grouped[task.scheduled_date]) {
        grouped[task.scheduled_date] = [];
      }
      grouped[task.scheduled_date].push(task);
    });
    return grouped;
  };

  const groupedTasks = groupTasksByDate();

  return (
    <div style={{ padding: '20px', fontFamily: 'sans-serif' }}>
      <h1>Study Planner</h1>

      <div style={{ marginBottom: '30px' }}>
        <h2>Subjects</h2>
        
        {!showAddSubject && (
          <button onClick={() => setShowAddSubject(true)}>Add Subject</button>
        )}

        {showAddSubject && (
          <form onSubmit={addSubject} style={{ marginTop: '10px', border: '1px solid #ccc', padding: '10px' }}>
            <div>
              <input
                type="text"
                placeholder="Subject name"
                value={newSubject.name}
                onChange={(e) => setNewSubject({ ...newSubject, name: e.target.value })}
                required
                style={{ width: '100%', marginBottom: '10px', padding: '5px' }}
              />
            </div>
            <div>
              <input
                type="text"
                placeholder="Topics (comma separated)"
                value={newSubject.topics}
                onChange={(e) => setNewSubject({ ...newSubject, topics: e.target.value })}
                required
                style={{ width: '100%', marginBottom: '10px', padding: '5px' }}
              />
            </div>
            <div>
              <input
                type="date"
                value={newSubject.deadline}
                onChange={(e) => setNewSubject({ ...newSubject, deadline: e.target.value })}
                required
                style={{ marginBottom: '10px', padding: '5px' }}
              />
            </div>
            <button type="submit">Save</button>
            <button type="button" onClick={() => setShowAddSubject(false)} style={{ marginLeft: '10px' }}>Cancel</button>
          </form>
        )}

        <div style={{ marginTop: '20px' }}>
          {subjects.map(subject => (
            <div key={subject.id} style={{ border: '1px solid #ccc', padding: '10px', marginBottom: '10px' }}>
              <h3>{subject.name}</h3>
              <p>Deadline: {subject.deadline}</p>
              <p>Topics: {subject.topics.join(', ')}</p>
              <button onClick={() => deleteSubject(subject.id)}>Delete</button>
            </div>
          ))}
        </div>
      </div>

      <div style={{ marginBottom: '30px' }}>
        <button onClick={generatePlan}>Generate Study Plan</button>
      </div>

      <div>
        <h2>Daily Schedule</h2>
        
        <div style={{ marginBottom: '20px' }}>
          <label>Filter by date: </label>
          <input
            type="date"
            value={selectedDate}
            onChange={(e) => {
              setSelectedDate(e.target.value);
              fetchTasks(e.target.value);
            }}
            style={{ padding: '5px' }}
          />
          <button onClick={() => { setSelectedDate(''); fetchTasks(); }} style={{ marginLeft: '10px' }}>Show All</button>
        </div>

        {Object.keys(groupedTasks).length === 0 && (
          <p>No tasks scheduled. Add subjects and generate a plan.</p>
        )}

        {Object.keys(groupedTasks).sort().map(date => (
          <div key={date} style={{ marginBottom: '20px' }}>
            <h3>{date}</h3>
            {groupedTasks[date].map(task => (
              <div
                key={task.id}
                style={{
                  border: '1px solid #ccc',
                  padding: '10px',
                  marginBottom: '5px',
                  backgroundColor: task.completed ? '#d4edda' : task.missed ? '#f8d7da' : 'white'
                }}
              >
                <div>
                  <strong>{task.subject_name}</strong>: {task.topic}
                </div>
                <div style={{ marginTop: '5px' }}>
                  {!task.completed && !task.missed && (
                    <>
                      <button onClick={() => updateTask(task.id, { completed: true })}>
                        Mark Complete
                      </button>
                      <button
                        onClick={() => updateTask(task.id, { missed: true })}
                        style={{ marginLeft: '10px' }}
                      >
                        Mark Missed
                      </button>
                    </>
                  )}
                  {task.completed && <span>✓ Completed</span>}
                  {task.missed && <span>✗ Missed (rescheduled)</span>}
                </div>
              </div>
            ))}
          </div>
        ))}
      </div>
    </div>
  );
}

export default App;