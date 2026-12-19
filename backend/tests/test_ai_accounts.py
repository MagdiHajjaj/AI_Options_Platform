import json
import sqlite3

import httpx
from fastapi.testclient import TestClient

from options_platform.core.config import Settings
from options_platform.main import create_app


INTENT = dict(symbol='DEMO', current_price=100, outlook='moderately_bullish', horizon_days=30,
              max_loss=500, objective='Compare eligible strategies', risk_preference='defined_risk')
CREDS = dict(email='research@example.com', password='test-unique-password')


def app_for(tmp_path, **kw):
    return create_app(Settings(_env_file=None, environment='test', database_path=str(tmp_path/'db.sqlite3'), **kw))


def test_registration_session_history_and_isolation(tmp_path):
    app=app_for(tmp_path)
    with TestClient(app) as first, TestClient(app) as second:
        assert first.get('/api/v1/auth/me').status_code==401
        assert first.post('/api/v1/ai/build',json={'intent':INTENT}).status_code==401
        registered=first.post('/api/v1/auth/register',json=CREDS)
        assert registered.status_code==201
        assert 'httponly' in registered.headers['set-cookie'].lower()
        assert first.get('/api/v1/auth/me').json()['email']==CREDS['email']
        assert first.post('/api/v1/auth/register',json=CREDS).status_code==409
        with sqlite3.connect(tmp_path/'db.sqlite3') as db:
            stored=db.execute('SELECT password FROM users').fetchone()[0]
            assert CREDS['password'] not in stored
        res=first.post('/api/v1/ai/build',json={'intent':INTENT})
        assert res.status_code==200,res.text
        result=res.json()
        assert result['is_sample'] and result['candidates']
        for c in result['candidates']:
            assert c['analysis']['max_loss']<=500
            assert 'Directional exposure' in c['dna']['traits']
            assert 'Unknown' in c['dna']['traits']['Event risk']
        assert len(first.get('/api/v1/research').json())==1
        second.post('/api/v1/auth/register',json={**CREDS,'email':'other@example.com'})
        assert second.get('/api/v1/research').json()==[]
        rid=result['research_id']
        assert second.post(f'/api/v1/research/{rid}/delete',json={}).status_code==404
        assert second.post(f'/api/v1/research/{rid}/explain/0',json={}).status_code==404
        assert first.post('/api/v1/auth/logout',json={}).status_code==200
        assert first.get('/api/v1/research').status_code==401
        assert first.post('/api/v1/auth/login',json={**CREDS,'password':'wrong-password-123'}).status_code==401
        assert first.post('/api/v1/auth/login',json=CREDS).status_code==200
        assert len(first.get('/api/v1/research').json())==1
        assert first.post(f'/api/v1/research/{rid}/delete',json={}).status_code==200
        assert first.get('/api/v1/research').json()==[]


def test_structured_ai_response_mock(tmp_path,monkeypatch):
    def fake_post(url,**kwargs):
        assert url.endswith('/responses') and kwargs['json']['store'] is False
        assert kwargs['json']['text']['format']['strict'] is True
        return httpx.Response(200,request=httpx.Request('POST',url),json={'status':'completed','output':[{'content':[{'type':'output_text','text':json.dumps(INTENT)}]}]})
    monkeypatch.setattr('options_platform.services.ai_research.httpx.post',fake_post)
    with TestClient(app_for(tmp_path,OPENAI_API_KEY='fake-test-key')) as c:
        c.post('/api/v1/auth/register',json=CREDS)
        res=c.post('/api/v1/ai/parse',json={'prompt':'Moderately bullish on DEMO, $500 risk'})
        assert res.status_code==200
        assert res.json()=={**INTENT, 'priority':'balanced','horizon_mode':'around',
                            'available_capital':None,'expected_move_pct':None,'target_price':None}


def test_missing_key_and_risk_cap(tmp_path):
    with TestClient(app_for(tmp_path)) as c:
        c.post('/api/v1/auth/register',json=CREDS)
        assert c.post('/api/v1/ai/parse',json={'prompt':'test prompt'}).status_code==503
        assert c.post('/api/v1/ai/build',json={'intent':{**INTENT,'symbol':None}}).status_code==422
        r=c.post('/api/v1/ai/build',json={'intent':{**INTENT,'max_loss':1}})
        assert r.status_code==200 and r.json()['candidates']==[]
        r=c.post('/api/v1/ai/build',json={'intent':{**INTENT,'horizon_days':80},'portfolio_value':10000})
        assert r.status_code==200
        assert {x['strategy']['kind'] for x in r.json()['candidates']}=={'bull_put_spread','bull_call_spread'}
        assert r.json()['excluded']['scenario'] > 0
        r=c.post('/api/v1/ai/build',json={'intent':{**INTENT,'horizon_days':80,'outlook':'bullish'}})
        assert 'long_call' in {x['strategy']['kind'] for x in r.json()['candidates']}
