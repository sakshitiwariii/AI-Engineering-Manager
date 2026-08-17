from pathlib import Path
from uuid import UUID

from django.conf import settings
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


class PDFReportGenerator:
    def __init__(self) -> None:
        self.output_dir = Path(settings.REPO_DIR) / "reports"
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def generate(self, report_data: dict, analysis_id: UUID) -> Path | None:
        output_path = self.output_dir / f"report_{analysis_id}.pdf"
        doc = SimpleDocTemplate(str(output_path), pagesize=letter)
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "Title",
            parent=styles["Heading1"],
            fontSize=22,
            textColor=colors.HexColor("#1e293b"),
            spaceAfter=20,
        )
        heading_style = ParagraphStyle(
            "Section",
            parent=styles["Heading2"],
            fontSize=14,
            textColor=colors.HexColor("#334155"),
            spaceBefore=16,
            spaceAfter=8,
        )
        body_style = styles["BodyText"]

        story = [
            Paragraph("AI Engineering Manager", title_style),
            Paragraph("Engineering Analysis & Architecture Report", styles["Heading2"]),
            Spacer(1, 0.2 * inch),
            Paragraph(f"<b>Overall Score:</b> {report_data.get('overall_score', 0):.1f}/100", body_style),
            Spacer(1, 0.2 * inch),
        ]

        # Project Description & Tech Stack
        agent_outputs = report_data.get("agent_outputs", {})
        project_analyzer = agent_outputs.get("project_analyzer", {})
        static_summary = report_data.get("static_analysis_summary", {})

        if project_analyzer or static_summary:
            story.append(Paragraph("Project Profile & Tech Stack", heading_style))
            summary_desc = project_analyzer.get("summary", "")
            if summary_desc:
                story.append(Paragraph(summary_desc, body_style))
                story.append(Spacer(1, 0.1 * inch))

            proj_type = project_analyzer.get("project_type", "Software Application")
            frameworks = ", ".join(project_analyzer.get("frameworks", [])) or "Standard Libraries"
            db = project_analyzer.get("database", "Standard / File Storage")
            deploy = ", ".join(project_analyzer.get("deployment", [])) or "Standard Environment"
            total_files = static_summary.get("total_files", 0)

            tech_data = [
                ["Property", "Details"],
                ["Project Type", proj_type],
                ["Core Frameworks", frameworks],
                ["Database / Storage", db],
                ["Deployment Target", deploy],
                ["Total Files Scanned", str(total_files)],
            ]
            tech_table = Table(tech_data, colWidths=[2.2 * inch, 4.3 * inch])
            tech_table.setStyle(
                TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ])
            )
            story.append(tech_table)
            story.append(Spacer(1, 0.2 * inch))

        story.append(Paragraph("Executive Summary", heading_style))
        story.append(Paragraph(report_data.get("executive_summary", "").replace("\n", "<br/>"), body_style))
        story.append(Spacer(1, 0.2 * inch))

        scores = report_data.get("scores", {})
        if scores:
            story.append(Paragraph("Score Breakdown", heading_style))
            score_data = [["Category", "Score"]] + [
                [k.replace("_", " ").title(), f"{v:.1f}"] for k, v in scores.items()
            ]
            table = Table(score_data, colWidths=[3 * inch, 1.5 * inch])
            table.setStyle(
                TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ])
            )
            story.append(table)
            story.append(Spacer(1, 0.2 * inch))

        # Domain Improvement Suggestions
        domain_recs: list[tuple[str, list[str]]] = []
        for domain, key_name in [
            ("Architecture Improvements", "architecture"),
            ("Security Hardening", "security"),
            ("Performance Optimizations", "performance"),
            ("Code Quality & Standards", "code_quality"),
            ("Testing & QA Strategy", "testing"),
            ("DevOps & CI/CD Enhancements", "devops"),
            ("Documentation Improvements", "documentation"),
        ]:
            out = agent_outputs.get(key_name, {})
            recs = out.get("recommendations", [])
            if recs:
                domain_recs.append((domain, recs))

        if domain_recs:
            story.append(Paragraph("Improvement Suggestions & Recommendations", heading_style))
            for domain_title, recs in domain_recs:
                story.append(Paragraph(f"<b>{domain_title}</b>", styles["Heading3"]))
                for rec in recs[:3]:
                    story.append(Paragraph(f"• {rec}", body_style))
                story.append(Spacer(1, 0.08 * inch))
            story.append(Spacer(1, 0.15 * inch))

        fixes = report_data.get("priority_fixes", [])
        if fixes:
            story.append(Paragraph("Priority Fixes", heading_style))
            for fix in fixes[:10]:
                story.append(
                    Paragraph(
                        f"<b>[{fix.get('severity', '').upper()}] {fix.get('title', '')}</b> ({fix.get('category', '')})<br/>"
                        f"{fix.get('description', '')}<br/>"
                        f"<i>Recommendation:</i> {fix.get('recommendation', '')}",
                        body_style,
                    )
                )
                story.append(Spacer(1, 0.1 * inch))

        improvements = report_data.get("future_improvements", [])
        if improvements:
            story.append(Paragraph("Strategic Future Improvements", heading_style))
            for item in improvements[:10]:
                story.append(
                    Paragraph(
                        f"<b>{item.get('title', '')}</b> ({item.get('category', '')})<br/>"
                        f"{item.get('description', '')}<br/>"
                        f"<i>Impact:</i> {item.get('impact', '')}",
                        body_style,
                    )
                )
                story.append(Spacer(1, 0.1 * inch))

        doc.build(story)
        return output_path
