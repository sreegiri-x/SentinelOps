import json
import pytest
from fastapi.testclient import TestClient
from sentinelops.api import create_app
from sentinelops import knowledge, mcp_queries


def test_retrieval_grounded(monkeypatch):
    monkeypatch.setenv('SENTINELOPS_OLLAMA','0')
    r=knowledge.answer('How do I investigate SSH failures?')
    assert r['mode'].startswith('retrieval-only')
    assert any(x['id']=='KB-01' for x in r['sources'])
    assert all(x['text'] in r['answer'] for x in r['sources'])
    assert not knowledge.answer('What is the capital of Mars?')['sources']


def test_ollama_rejected_fallback(monkeypatch):
    monkeypatch.setenv('SENTINELOPS_OLLAMA','1')
    def reject(*_): raise ValueError('unverified')
    monkeypatch.setattr(knowledge,'ollama_extract',reject)
    assert 'rejected' in knowledge.answer('SSH failures')['mode']


def test_knowledge_endpoint(tmp_path):
    with TestClient(create_app(tmp_path/'kb.db',False)) as client:
        assert client.post('/api/knowledge',json={'question':'SSH failures'}).json()['sources']
        assert client.post('/api/knowledge',json={'question':'x'*501}).status_code==422


def test_mcp_queries(monkeypatch):
    monkeypatch.setattr(mcp_queries,'_get',lambda path,params=None: {'path':path,'params':params})
    assert mcp_queries.alerts(10,0,'open')['params']['limit']==10
    assert mcp_queries.incident('a'*64)['path']=='/api/incidents/'+'a'*64
    assert mcp_queries.assets()['path']=='/api/assets'
    assert mcp_queries.incidents()['path']=='/api/incidents'
    with pytest.raises(ValueError): mcp_queries.incident('../../etc/passwd')
    with pytest.raises(ValueError): mcp_queries.alerts(51)
    with pytest.raises(ValueError): mcp_queries.alerts(status='fake')


@pytest.mark.parametrize("case", ["exact", "invented", "negative", "boolean", "missing", "empty", "too_many", "oversize", "offline"])
def test_ollama_response_validation(monkeypatch, case):
    import httpx

    monkeypatch.setenv("SENTINELOPS_OLLAMA", "1")
    question = "SSH failures"
    source = knowledge.retrieve(question)[0]
    sentence = source["text"].split(". ")[0] + "."

    def respond(request):
        assert str(request.url) == "http://127.0.0.1:11434/api/generate"
        assert request.method == "POST"
        assert question in json.loads(request.content)["prompt"]
        if case == "offline":
            raise httpx.ConnectError("unavailable")
        if case == "oversize":
            return httpx.Response(200, content=b"x"*64001)
        selections = {"exact": [0, 0], "invented": [999], "negative": [-1],
                      "boolean": [True], "empty": [], "too_many": [0, 1, 2, 3]}
        output = {"indices": selections[case]} if case in selections else {"text": "invented"}
        return httpx.Response(200, json={"response": json.dumps(output)})

    client = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **kw: client(transport=httpx.MockTransport(respond), **kw))
    result = knowledge.answer(question)
    assert result["sources"] == [source]
    if case == "exact":
        assert result["answer"] == f"[{source['id']}] {sentence}"
        assert result["mode"].startswith("ollama-assisted")
    else:
        assert "retrieval-only" in result["mode"]
        assert "invented" not in result["answer"]
