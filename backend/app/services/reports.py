import csv
import io
from datetime import datetime, timezone
from typing import Tuple

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.models import CompetitorAnalysis, CrawlJob, CrawledPage, GSCMetric, Keyword, Project, SEOIssue


def _load_report_data(db: Session, project: Project):
    latest = db.scalar(
        select(CrawlJob)
        .where(CrawlJob.project_id == project.id, CrawlJob.status == "completed")
        .order_by(desc(CrawlJob.completed_at))
        .limit(1)
    )
    pages = (
        db.scalars(select(CrawledPage).where(CrawledPage.crawl_job_id == latest.id)).all()
        if latest
        else []
    )
    issues = (
        db.scalars(select(SEOIssue).where(SEOIssue.crawl_job_id == latest.id)).all()
        if latest
        else []
    )
    keywords = db.scalars(
        select(Keyword).where(Keyword.project_id == project.id).order_by(Keyword.tf_idf_score.desc())
    ).all()
    competitors = db.scalars(
        select(CompetitorAnalysis).where(CompetitorAnalysis.project_id == project.id)
    ).all()
    gsc_rows = db.scalars(select(GSCMetric).where(GSCMetric.project_id == project.id).limit(200)).all()
    return latest, pages, issues, keywords, competitors, gsc_rows


def generate_pdf_report(db: Session, project: Project) -> Tuple[bytes, str]:
    latest, pages, issues, keywords, competitors, _ = _load_report_data(db, project)
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, rightMargin=40, leftMargin=40, topMargin=40, bottomMargin=40)
    styles = getSampleStyleSheet()
    brand_label = (project.brand_name or "").strip() or "Splora360"
    raw_hex = (project.brand_color or "#5146D8").strip()
    if not (len(raw_hex) in (4, 7) and raw_hex.startswith("#")):
        raw_hex = "#5146D8"
    try:
        indigo = colors.HexColor(raw_hex)
    except Exception:
        indigo = colors.HexColor("#5146D8")
    ink = colors.HexColor("#171B35")
    lavender = colors.HexColor("#EDEBFC")

    title_style = ParagraphStyle("SploraTitle", parent=styles["Title"], textColor=indigo, fontSize=20, spaceAfter=6)
    h2_style = ParagraphStyle("SploraH2", parent=styles["Heading2"], textColor=ink, fontSize=13, spaceBefore=14, spaceAfter=6)
    body_style = ParagraphStyle("SploraBody", parent=styles["Normal"], fontSize=9.5, leading=13)

    story = [
        Paragraph(f"{brand_label} SEO Intelligence Report — {project.name}", title_style),
        Paragraph(
            f"Domain: {project.domain} &nbsp;|&nbsp; Base URL: {project.base_url} &nbsp;|&nbsp; "
            f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
            body_style,
        ),
        Spacer(1, 10),
        Paragraph(
            "<b>Data Provenance Policy:</b> Metrics in this report reflect measured crawl observations and "
            "deterministic scoring. Metrics requiring paid third-party indices are marked N/A.",
            body_style,
        ),
    ]

    if latest:
        story.append(Paragraph("5-Pillar Splora Orbit Score Breakdown", h2_style))
        score_data = [
            ["Overall Score", "Technical", "Content", "Performance", "Links", "Indexability"],
            [
                f"{latest.overall_score}/100",
                f"{latest.technical_score}",
                f"{latest.content_score}",
                f"{latest.performance_score}",
                f"{latest.links_score}",
                f"{latest.indexability_score}",
            ],
        ]
        t = Table(score_data, colWidths=[90, 88, 88, 92, 82, 92])
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), indigo),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("BACKGROUND", (0, 1), (-1, 1), lavender),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E5E7F0")),
                    ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(t)

        story.append(Paragraph("AI Search Readiness (AEO · GEO · E-E-A-T)", h2_style))
        ai_data = [
            ["SEO Score", "AEO (Answer Engine)", "GEO (Generative AI)", "E-E-A-T Trust", "/llms.txt"],
            [
                f"{latest.overall_score}/100",
                f"{latest.aeo_score if latest.aeo_score is not None else 'N/A'}",
                f"{latest.geo_score if latest.geo_score is not None else 'N/A'}",
                f"{latest.eeat_score if latest.eeat_score is not None else 'N/A'}",
                "Found" if latest.llms_txt_found else "Missing",
            ],
        ]
        at = Table(ai_data, colWidths=[96, 118, 118, 108, 92])
        at.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), ink),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("BACKGROUND", (0, 1), (-1, 1), lavender),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E5E7F0")),
                    ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(at)

        story.append(Paragraph(f"Top Audit Findings ({len(issues)} total issues across {len(pages)} pages)", h2_style))
        issue_rows = [["Rule", "Severity", "Pillar", "Issue", "Affected URL"]]
        for iss in issues[:25]:
            issue_rows.append(
                [
                    iss.rule_id,
                    iss.severity.upper(),
                    iss.category.title(),
                    iss.title[:45],
                    (iss.affected_url or "Site-wide")[:42],
                ]
            )
        it = Table(issue_rows, colWidths=[58, 58, 72, 165, 179])
        it.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), ink),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#E5E7F0")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F7F8FC")]),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(it)
    else:
        story.append(Paragraph("No completed crawl jobs yet. Run a site crawl to populate audit findings.", body_style))

    if keywords:
        story.append(Paragraph("Top Extracted Keywords", h2_style))
        kw_rows = [["Keyword", "Source", "Frequency", "TF-IDF", "Search Vol"]]
        for kw in keywords[:15]:
            kw_rows.append(
                [
                    kw.keyword[:40],
                    kw.source,
                    str(kw.frequency),
                    str(kw.tf_idf_score or "N/A"),
                    str(kw.search_volume) if kw.search_volume is not None else "N/A",
                ]
            )
        kt = Table(kw_rows, colWidths=[180, 120, 70, 75, 87])
        kt.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), indigo),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#E5E7F0")),
                ]
            )
        )
        story.append(kt)

    if competitors:
        story.append(Paragraph("Competitor Benchmarks", h2_style))
        comp_rows = [["Competitor", "Overall", "Technical", "Content", "Performance", "Pages"]]
        for c in competitors[:10]:
            comp_rows.append(
                [
                    c.competitor_domain,
                    str(c.overall_score or "N/A"),
                    str(c.technical_score or "N/A"),
                    str(c.content_score or "N/A"),
                    str(c.performance_score or "N/A"),
                    str(c.pages_analyzed),
                ]
            )
        ct = Table(comp_rows, colWidths=[160, 70, 75, 75, 85, 67])
        ct.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), ink),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#E5E7F0")),
                ]
            )
        )
        story.append(ct)

    doc.build(story)
    return buf.getvalue(), f"splora360-{project.domain}-report.pdf"


def generate_xlsx_report(db: Session, project: Project) -> Tuple[bytes, str]:
    latest, pages, issues, keywords, competitors, gsc_rows = _load_report_data(db, project)
    wb = Workbook()
    header_fill = PatternFill(start_color="5146D8", end_color="5146D8", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    def _style_header(ws):
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="left")

    # Sheet 1: Summary
    ws_sum = wb.active
    ws_sum.title = "Summary"
    ws_sum.append(["Metric", "Value", "Provenance"])
    _style_header(ws_sum)
    ws_sum.append(["Project", project.name, "User Config"])
    ws_sum.append(["Domain", project.domain, "User Config"])
    if latest:
        ws_sum.append(["Overall Score", latest.overall_score, "Estimated (Weighted)"])
        ws_sum.append(["Technical Score", latest.technical_score, "Estimated (Weighted)"])
        ws_sum.append(["Content Score", latest.content_score, "Estimated (Weighted)"])
        ws_sum.append(["Performance Score", latest.performance_score, "Estimated (Weighted)"])
        ws_sum.append(["Links Score", latest.links_score, "Estimated (Weighted)"])
        ws_sum.append(["Indexability Score", latest.indexability_score, "Estimated (Weighted)"])
        ws_sum.append(["AEO Score (Answer Engine)", latest.aeo_score if latest.aeo_score is not None else "N/A", "Deterministic Crawl Signals"])
        ws_sum.append(["GEO Score (Generative AI)", latest.geo_score if latest.geo_score is not None else "N/A", "Deterministic Crawl Signals"])
        ws_sum.append(["E-E-A-T Trust Score", latest.eeat_score if latest.eeat_score is not None else "N/A", "Deterministic Crawl Signals"])
        ws_sum.append(["llms.txt Found", str(bool(latest.llms_txt_found)), "Measured"])
        ws_sum.append(["Pages Crawled", latest.pages_crawled, "Measured"])
        ws_sum.append(["Robots.txt Found", str(latest.robots_txt_found), "Measured"])
        ws_sum.append(["Sitemap Found", str(latest.sitemap_found), "Measured"])

    # Sheet 2: Pages
    ws_pages = wb.create_sheet("Crawled Pages")
    ws_pages.append(["URL", "Status", "Response (ms)", "Title", "Title Len", "Meta Desc Len", "H1 Count", "Words", "Missing Alt", "Page Score"])
    _style_header(ws_pages)
    for p in pages:
        ws_pages.append([
            p.final_url, p.status_code, p.response_time_ms, p.title or "", p.title_length,
            p.meta_description_length, p.h1_count, p.word_count, p.images_missing_alt, p.page_score
        ])

    # Sheet 3: Issues
    ws_iss = wb.create_sheet("SEO Issues")
    ws_iss.append(["Rule ID", "Category", "Severity", "Title", "Affected URL", "Evidence", "Recommendation"])
    _style_header(ws_iss)
    for i in issues:
        ws_iss.append([i.rule_id, i.category, i.severity, i.title, i.affected_url or "Site-wide", i.evidence or "", i.recommendation])

    # Sheet 4: Keywords
    ws_kw = wb.create_sheet("Keywords")
    ws_kw.append(["Keyword", "Source", "Frequency", "TF-IDF", "In Title", "In H1", "Search Volume"])
    _style_header(ws_kw)
    for k in keywords:
        ws_kw.append([
            k.keyword, k.source, k.frequency, k.tf_idf_score, k.in_title, k.in_h1,
            k.search_volume if k.search_volume is not None else "N/A"
        ])

    # Sheet 5: Competitors
    ws_comp = wb.create_sheet("Competitors")
    ws_comp.append(["Domain", "Status", "Overall", "Technical", "Content", "Performance", "Pages", "Avg Words", "Avg Resp (ms)"])
    _style_header(ws_comp)
    for c in competitors:
        ws_comp.append([
            c.competitor_domain, c.status, c.overall_score, c.technical_score,
            c.content_score, c.performance_score, c.pages_analyzed, c.avg_word_count, c.avg_response_ms
        ])

    if gsc_rows:
        ws_gsc = wb.create_sheet("GSC Metrics")
        ws_gsc.append(["Date", "Query", "Page", "Clicks", "Impressions", "CTR (%)", "Position"])
        _style_header(ws_gsc)
        for g in gsc_rows:
            ws_gsc.append([g.date or "", g.query or "", g.page or "", g.clicks, g.impressions, g.ctr, g.position])

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue(), f"splora360-{project.domain}-audit.xlsx"


def generate_csv_report(db: Session, project: Project, dataset: str = "issues") -> Tuple[bytes, str]:
    latest, pages, issues, keywords, _, _ = _load_report_data(db, project)
    buf = io.StringIO()
    writer = csv.writer(buf)

    if dataset == "pages":
        writer.writerow(["url", "status_code", "response_time_ms", "ttfb_ms", "title", "word_count", "h1_count", "images_missing_alt", "page_score"])
        for p in pages:
            writer.writerow([p.final_url, p.status_code, p.response_time_ms, p.ttfb_ms, p.title or "", p.word_count, p.h1_count, p.images_missing_alt, p.page_score])
    elif dataset == "keywords":
        writer.writerow(["keyword", "source", "frequency", "tf_idf_score", "in_title", "in_h1", "in_meta", "search_volume"])
        for k in keywords:
            writer.writerow([k.keyword, k.source, k.frequency, k.tf_idf_score, k.in_title, k.in_h1, k.in_meta, "N/A" if k.search_volume is None else k.search_volume])
    else:
        writer.writerow(["rule_id", "category", "severity", "title", "affected_url", "evidence", "recommendation"])
        for i in issues:
            writer.writerow([i.rule_id, i.category, i.severity, i.title, i.affected_url or "Site-wide", i.evidence or "", i.recommendation])

    return buf.getvalue().encode("utf-8"), f"splora360-{project.domain}-{dataset}.csv"
