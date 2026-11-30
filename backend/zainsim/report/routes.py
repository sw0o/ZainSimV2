from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from ..auth.service import current_user
from ..db import get_db
from ..models import User
from .build import build
from .render import render

r = APIRouter(prefix="/api")

# The page is self-contained: inline style and one inline script for the print button.
CSP = "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none'"


@r.get("/attempts/{aid}/report.json")
def report_json(aid: int, missed: bool = Query(True), db: Session = Depends(get_db), u: User = Depends(current_user)):
    return build(db, u, aid, include_missed=missed)


@r.get("/attempts/{aid}/report.html")
def report_html(aid: int, missed: bool = Query(True), download: bool = Query(False), db: Session = Depends(get_db), u: User = Depends(current_user)):
    d = build(db, u, aid, include_missed=missed)
    h = {"Content-Security-Policy": CSP}
    if download:
        h["Content-Disposition"] = f'attachment; filename="zainsim-report-{aid}.html"'
    return Response(render(d), media_type="text/html; charset=utf-8", headers=h)
