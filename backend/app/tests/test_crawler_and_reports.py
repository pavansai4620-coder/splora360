from http.server import BaseHTTPRequestHandler, HTTPServer
import threading

from app.core.config import get_settings
from app.models import CrawlJob, Project, User
from app.services.crawler.runner import execute_crawl_job
from app.services.reports import generate_csv_report, generate_pdf_report, generate_xlsx_report


class _MockSiteHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        return

    def do_GET(self):
        if self.path == "/robots.txt":
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(b"User-agent: *\nAllow: /\n")
            return
        if self.path == "/checklist.csv":
            self.send_response(200)
            self.send_header("Content-Type", "text/csv")
            self.end_headers()
            self.wfile.write(b"col1,col2\nval1,val2\n")
            return
        if self.path in ("/about", "/about/"):
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(
                b"<html><head><title>About Splora360 Test Site</title>"
                b"<meta name='description' content='Learn about our technical SEO testing platform and architecture.'/>"
                b"<meta name='viewport' content='width=device-width, initial-scale=1'/>"
                b"</head><body><h1>About Us</h1><p>" + (b"technical seo audit intelligence " * 40) + b"</p>"
                b"<a href='/'>Home</a></body></html>"
            )
            return

        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(
            b"<html><head><title>Home | Splora360 Demo Testing Site</title>"
            b"<meta name='description' content='Splora360 open source SEO platform crawling engine test homepage.'/>"
            b"<meta name='viewport' content='width=device-width, initial-scale=1'/>"
            b"</head><body><h1>Welcome to Demo</h1><p>" + (b"search engine optimization analytics " * 45) + b"</p>"
            b"<a href='/about'>About Page</a><a href='/about/'>About Trailing Slash</a>"
            b"<a href='/checklist.csv'>Download CSV</a></body></html>"
        )


def test_real_http_crawl_and_report_generation(db_session, monkeypatch):
    server = HTTPServer(("127.0.0.1", 0), _MockSiteHandler)
    port = server.server_address[1]
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()

    try:
        settings = get_settings()
        monkeypatch.setattr(settings, "ALLOW_PRIVATE_NETWORK_CRAWLS", True)
        monkeypatch.setattr("app.services.crawler.runner.SessionLocal", lambda: db_session)
        # Prevent closing our shared test session inside execute_crawl_job
        monkeypatch.setattr(db_session, "close", lambda: None)

        user = User(email="crawler@test.local", full_name="Crawler", hashed_password="x", role="user")
        db_session.add(user)
        db_session.commit()

        project = Project(
            owner_id=user.id,
            name="Local Test Site",
            domain="127.0.0.1",
            base_url=f"http://127.0.0.1:{port}/",
            max_pages=5,
            max_depth=2,
            crawl_delay_ms=0,
        )
        db_session.add(project)
        db_session.commit()

        job = CrawlJob(project_id=project.id, status="queued", engine="httpx_bs4")
        db_session.add(job)
        db_session.commit()

        execute_crawl_job(job.id)
        db_session.refresh(job)

        assert job.status == "completed"
        assert job.pages_crawled == 2
        assert job.robots_txt_found is True
        assert job.overall_score is not None

        pdf_bytes, pdf_name = generate_pdf_report(db_session, project)
        assert pdf_bytes.startswith(b"%PDF")
        assert pdf_name.endswith(".pdf")

        xlsx_bytes, xlsx_name = generate_xlsx_report(db_session, project)
        assert xlsx_bytes[:2] == b"PK"
        assert xlsx_name.endswith(".xlsx")

        csv_bytes, csv_name = generate_csv_report(db_session, project, dataset="pages")
        assert b"url,status_code" in csv_bytes
        assert csv_name.endswith(".csv")
    finally:
        server.shutdown()
        server.server_close()
