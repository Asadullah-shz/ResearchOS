from fastapi.testclient import TestClient
from app.main import app
from app import store

client = TestClient(app)

def test_health():
    response = client.get('/health')
    assert response.status_code == 200
    assert response.json()['status'] == 'ok'

def test_project_paper_and_note(monkeypatch, tmp_path):
    monkeypatch.setattr(store.settings, 'database_url', f'sqlite:///{tmp_path}/test.db')
    store.init_db()
    project = client.post('/api/v1/projects', json={'name':'Test project','description':'test','research_question':'Does API work?'})
    assert project.status_code == 201
    pid = project.json()['id']
    paper = client.post(f'/api/v1/projects/{pid}/papers', json={'title':'Test paper','authors':['A. Author'],'year':2024,'doi':'10.1234/test'})
    assert paper.status_code == 201
    assert client.get(f'/api/v1/projects/{pid}/papers').json()[0]['title'] == 'Test paper'
    note = client.post(f'/api/v1/projects/{pid}/notes', json={'title':'Idea','content':'An insight'})
    assert note.status_code == 201
    assert client.get(f'/api/v1/projects/{pid}/notes').json()[0]['content'] == 'An insight'

def test_missing_project_returns_404():
    assert client.get('/api/v1/projects/not-found').status_code == 404
