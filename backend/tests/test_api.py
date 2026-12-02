import os
from uuid import uuid4
from fastapi.testclient import TestClient

os.environ["DATABASE_URL"] = "sqlite:///./test_job_tracker.db"
from app.main import app
from app.database import Base, engine

Base.metadata.drop_all(bind=engine)
Base.metadata.create_all(bind=engine)
client = TestClient(app)

def token_for_user():
    r = client.post('/api/auth/register', json={'name':'Test User','email':f'{uuid4().hex}@example.com','password':'testpassword123'})
    assert r.status_code == 201, r.text
    return r.json()['access_token']

def test_health():
    assert client.get('/health').json()['status'] == 'ok'

def test_auth_application_and_analytics():
    token = token_for_user(); headers = {'Authorization': f'Bearer {token}'}
    assert client.get('/api/auth/me', headers=headers).status_code == 200
    created = client.post('/api/applications', headers=headers, json={'company':'OpenAI','role':'Software Engineer','status':'Applied','applied_date':'2026-12-02'})
    assert created.status_code == 201, created.text
    app_id = created.json()['id']
    changed = client.put(f'/api/applications/{app_id}', headers=headers, json={'company':'OpenAI','role':'Software Engineer','status':'Interview','applied_date':'2026-12-02'})
    assert changed.status_code == 200 and changed.json()['status'] == 'Interview'
    assert client.get('/api/analytics', headers=headers).json()['interview'] == 1

def test_tasks_and_keyword_analysis():
    token = token_for_user(); headers = {'Authorization': f'Bearer {token}'}
    task = client.post('/api/tasks', headers=headers, json={'title':'Follow up with recruiter','priority':'High'})
    assert task.status_code == 201
    done = client.patch(f"/api/tasks/{task.json()['id']}/complete", headers=headers)
    assert done.status_code == 200 and done.json()['completed'] is True
    result = client.post('/api/keywords/analyze', headers=headers, json={'job_description':'We need Python developer with SQL, React and Docker experience','resume_text':'Python, SQL and React developer'})
    assert result.status_code == 200 and 'docker' in result.json()['missing']
