"""HTML page routes for IVP info, application form, revision link, and manager portal."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.security import get_active_session

router = APIRouter(tags=["pages"])


def _serve_html(filename: str) -> FileResponse:
    path = settings.static_dir / filename
    if not path.is_file():
        raise HTTPException(status_code=404, detail=f"Page '{filename}' not found.")
    return FileResponse(str(path), media_type="text/html; charset=utf-8")


@router.get("/")
def ivp_overview_page():
    return _serve_html("ivp.html")


@router.get("/apply")
def application_form_page():
    return _serve_html("index.html")


@router.get("/revision/{token}")
def revision_page(token: str):
    _ = token
    return _serve_html("revision.html")


@router.get("/manager/login")
def manager_login_page(request: Request, db: Session = Depends(get_db)):
    if get_active_session(request, db):
        return RedirectResponse(url="/manager", status_code=302)
    return _serve_html("manager-login.html")


@router.get("/manager")
def manager_dashboard_page(request: Request, db: Session = Depends(get_db)):
    if not get_active_session(request, db):
        return RedirectResponse(url="/manager/login", status_code=302)
    return _serve_html("manager.html")


@router.get("/manager/applications/{app_id}")
def manager_detail_page(app_id: int, request: Request, db: Session = Depends(get_db)):
    _ = app_id
    if not get_active_session(request, db):
        return RedirectResponse(url="/manager/login", status_code=302)
    return _serve_html("manager-detail.html")
