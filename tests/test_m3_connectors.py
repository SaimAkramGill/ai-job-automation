from app.connectors import detect_connector, NormalizedJob


def test_greenhouse_board_url_detection():
    kind, config = detect_connector("https://boards.greenhouse.io/acme/jobs/123")
    assert kind == "greenhouse"
    assert config["board_token"] == "acme"


def test_lever_site_url_detection():
    kind, config = detect_connector("https://jobs.lever.co/acme/abc-123")
    assert kind == "lever"
    assert config["site"] == "acme"


def test_workday_requires_explicit_tenant_mapping():
    kind, config = detect_connector("https://acme.wd3.myworkdayjobs.com/en-US/External")
    assert kind is None
    assert config["host"] == "acme.wd3.myworkdayjobs.com"


def test_normalized_job_hash_is_stable():
    job = NormalizedJob(external_id="1", title="AI Engineer", company="Acme", location="Graz")
    assert job.content_hash == job.content_hash
    assert len(job.content_hash) == 64
