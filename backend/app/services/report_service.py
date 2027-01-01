"""Academic PDF and DOCX report generation service persisted in object storage."""

from __future__ import annotations

import asyncio
import io
import uuid
from xml.sax.saxutils import escape

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.report import GeneratedReport
from app.models.user import User
from app.services.comparison_service import comparison_service
from app.services.research_gap_service import research_gap_service
from app.services.storage_service import storage_service
from app.services.summary_service import summary_service
from app.utils.memory_monitor import memory_monitor


def _build_pdf_bytes(title: str, sections: list[tuple[str, list[str]]], table_data: list[list[str]] | None = None) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import LETTER
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=LETTER,
        leftMargin=48,
        rightMargin=48,
        topMargin=52,
        bottomMargin=52,
        title=title,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Heading1"],
        fontSize=18,
        leading=22,
        spaceAfter=10,
        textColor=colors.HexColor("#18181B"),
    )
    h2_style = ParagraphStyle(
        "ReportH2",
        parent=styles["Heading2"],
        fontSize=13,
        leading=17,
        spaceBefore=12,
        spaceAfter=6,
        textColor=colors.HexColor("#0F766E"),
    )
    body_style = ParagraphStyle(
        "ReportBody",
        parent=styles["Normal"],
        fontSize=10,
        leading=14,
        spaceAfter=6,
        textColor=colors.HexColor("#27272A"),
    )

    story = [
        Paragraph("PaperMindAI Academic Report", styles["Italic"]),
        Spacer(1, 4),
        Paragraph(escape(title), title_style),
        Spacer(1, 8),
    ]

    for heading, paragraphs in sections:
        story.append(Paragraph(escape(heading), h2_style))
        for p in paragraphs:
            story.append(Paragraph(escape(p), body_style))

    if table_data:
        story.append(Spacer(1, 10))
        story.append(Paragraph("Structured Comparison Matrix", h2_style))
        wrapped_rows = [
            [Paragraph(escape(str(cell)[:500]), body_style) for cell in row]
            for row in table_data
        ]
        col_count = len(table_data[0])
        col_width = (LETTER[0] - 96) / max(1, col_count)
        tbl = Table(wrapped_rows, colWidths=[col_width] * col_count, repeatRows=1)
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F0FDFA")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#134E4A")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D4D4D8")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("PADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(tbl)

    doc.build(story)
    return buf.getvalue()


def _build_docx_bytes(title: str, sections: list[tuple[str, list[str]]], table_data: list[list[str]] | None = None) -> bytes:
    from docx import Document
    from docx.shared import Pt

    document = Document()
    subtitle = document.add_paragraph("PaperMindAI Academic Report")
    subtitle.runs[0].italic = True
    heading = document.add_heading(title, level=1)
    for run in heading.runs:
        run.font.size = Pt(18)

    for sec_title, paragraphs in sections:
        document.add_heading(sec_title, level=2)
        for p in paragraphs:
            document.add_paragraph(p)

    if table_data:
        document.add_heading("Structured Comparison Matrix", level=2)
        table = document.add_table(rows=len(table_data), cols=len(table_data[0]))
        table.style = "Table Grid"
        for r_idx, row in enumerate(table_data):
            for c_idx, val in enumerate(row):
                table.cell(r_idx, c_idx).text = str(val)

    buf = io.BytesIO()
    document.save(buf)
    return buf.getvalue()


class ReportService:
    async def generate_report(
        self,
        db: AsyncSession,
        user: User,
        report_type: str,
        source_id: str,
        file_format: str = "pdf",
        title: str | None = None,
    ) -> GeneratedReport:
        memory_monitor.check_memory_budget("report_generation")

        sections: list[tuple[str, list[str]]] = []
        table_data: list[list[str]] | None = None
        default_title = "Research Report"

        if report_type == "summary":
            summary, paper_title = await summary_service.get_summary(db, user.id, source_id)
            default_title = f"Summary Report: {paper_title}"
            sections = [
                ("Concise Overview", [summary.concise_summary]),
                ("Detailed Analysis", [summary.detailed_summary]),
                ("Research Objectives", [f"• {o}" for o in summary.objectives] or ["None listed"]),
                ("Methodology", [summary.methodology]),
                ("Key Findings", [f"• {f}" for f in summary.findings] or ["None listed"]),
                ("Limitations", [f"• {lim}" for lim in summary.limitations] or ["None listed"]),
                ("Conclusions", [summary.conclusions]),
            ]
        elif report_type == "comparison":
            comp = await comparison_service.get_comparison(db, user.id, source_id)
            default_title = f"Comparison Report: {comp.title}"
            sections = [("Cross-Paper Synthesis", [comp.synthesis])]
            headers = [
                "Paper",
                "Objectives",
                "Methodology",
                "Datasets",
                "Models",
                "Results",
                "Limitations",
            ]
            rows = [headers]
            for item in comp.comparison_matrix:
                rows.append(
                    [
                        item.get("paper_title", ""),
                        item.get("objectives", ""),
                        item.get("methodologies", ""),
                        item.get("datasets", ""),
                        item.get("models", ""),
                        item.get("results", ""),
                        item.get("limitations", ""),
                    ]
                )
            table_data = rows
        elif report_type == "research_gaps":
            gap = await research_gap_service.get_analysis(db, user.id, source_id)
            default_title = f"Research Gap Report: {gap.title}"
            sections = [
                ("Overview", [gap.overview or "Research gap synthesis."]),
                ("Common Themes", [f"• {t}" for t in gap.common_themes] or ["None listed"]),
                (
                    "Source-Supported Claims",
                    [
                        f"• {c.get('claim', '')} ({c.get('paper_title', '')}, {c.get('page_reference', '')})"
                        for c in gap.source_supported_claims
                    ]
                    or ["None listed"],
                ),
                (
                    "Existing Limitations",
                    [
                        f"• {x.get('limitation', '')} ({x.get('paper_title', '')})"
                        for x in gap.existing_limitations
                    ]
                    or ["None listed"],
                ),
                (
                    "Unexplored Directions (AI-Proposed)",
                    [f"• {d}" for d in gap.unexplored_directions] or ["None listed"],
                ),
                (
                    "Research Opportunities (AI-Proposed)",
                    [
                        f"• {o.get('title', '')}: {o.get('rationale', '')} — {o.get('proposed_approach', '')}"
                        for o in gap.research_opportunities
                    ]
                    or ["None listed"],
                ),
            ]
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported report_type: {report_type}",
            )

        final_title = (title or default_title).strip()[:300]

        def _render() -> bytes:
            with memory_monitor.track("report"):
                if file_format == "docx":
                    return _build_docx_bytes(final_title, sections, table_data)
                return _build_pdf_bytes(final_title, sections, table_data)

        content_bytes = await asyncio.to_thread(_render)

        report_id = str(uuid.uuid4())
        ext = "docx" if file_format == "docx" else "pdf"
        storage_key = f"reports/{user.id}/{report_id}.{ext}"
        await storage_service.save_bytes(storage_key, content_bytes)

        record = GeneratedReport(
            id=report_id,
            user_id=user.id,
            title=final_title,
            report_type=report_type,
            file_format=ext,
            source_id=source_id,
            storage_key=storage_key,
            file_size_bytes=len(content_bytes),
        )
        try:
            db.add(record)
            await db.commit()
            await db.refresh(record)
        except Exception:
            await db.rollback()
            await storage_service.delete_file(storage_key)
            raise
        return record

    async def list_reports(
        self,
        db: AsyncSession,
        user_id: str,
        limit: int | None = None,
        offset: int = 0,
    ) -> list[GeneratedReport]:
        stmt = (
            select(GeneratedReport)
            .where(GeneratedReport.user_id == user_id)
            .order_by(GeneratedReport.created_at.desc(), GeneratedReport.id.asc())
        )
        if offset:
            stmt = stmt.offset(offset)
        if limit is not None:
            stmt = stmt.limit(limit)
        rows = (await db.execute(stmt)).scalars().all()
        return list(rows)

    async def get_report(
        self, db: AsyncSession, user_id: str, report_id: str
    ) -> GeneratedReport:
        row = (
            await db.execute(
                select(GeneratedReport).where(
                    GeneratedReport.id == report_id,
                    GeneratedReport.user_id == user_id,
                )
            )
        ).scalar_one_or_none()
        if row is None:
            raise HTTPException(status_code=404, detail="Report not found.")
        return row

    async def delete_report(
        self, db: AsyncSession, user_id: str, report_id: str
    ) -> None:
        rep = await self.get_report(db, user_id, report_id)
        key = rep.storage_key
        await db.delete(rep)
        await db.commit()
        await storage_service.delete_file(key)


report_service = ReportService()
