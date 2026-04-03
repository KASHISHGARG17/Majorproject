import datetime as dt
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, Response, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import and_
from sqlalchemy.orm import Session

from .config import settings
from .db import get_db
from .models import ChatMessage, ChatSession, MoodEntry, User, init_db
from .schemas import (
    ChatHistoryOut,
    ChatReplyOut,
    ChatSendIn,
    ChatMessageOut,
    InsightsOut,
    LoginIn,
    MoodIn,
    MoodOut,
    MoodSeriesOut,
    RegisterIn,
    UserOut,
)
from .security import create_access_token, get_current_user, hash_password, verify_password
from .services.ai_client import generate_assistant_reply
from .services.insights import compute_insights


app = FastAPI(title=settings.APP_NAME)
BASE_DIR = Path(__file__).resolve().parent.parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")


@app.on_event("startup")
def _startup() -> None:
    init_db()


@app.get("/", response_class=HTMLResponse)
def home(request: Request, db: Session = Depends(get_db)):
    # If cookie exists, show dashboard; otherwise login.
    try:
        get_current_user(request, db=db)
        return RedirectResponse(url="/dashboard", status_code=302)
    except HTTPException:
        return RedirectResponse(url="/login", status_code=302)


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    return templates.TemplateResponse(request, "login.html", {"app_name": settings.APP_NAME})


@app.get("/register", response_class=HTMLResponse)
def register_page(request: Request):
    return templates.TemplateResponse(request, "register.html", {"app_name": settings.APP_NAME})


@app.get("/resources", response_class=HTMLResponse)
def resources_page(request: Request):
    return templates.TemplateResponse(request, "resources.html", {"app_name": settings.APP_NAME})


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard_page(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db=db)
    return templates.TemplateResponse(
        request,
        "dashboard.html",
        {"app_name": settings.APP_NAME, "user": UserOut.model_validate(user)},
    )


@app.post("/api/auth/register", response_model=UserOut)
def api_register(payload: RegisterIn, response: Response, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == payload.email.lower().strip()).first()
    if existing:
        raise HTTPException(status_code=409, detail="Email is already registered")

    user = User(
        email=payload.email.lower().strip(),
        password_hash=hash_password(payload.password),
        name=payload.name.strip() if payload.name else "User",
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id)
    response.set_cookie(
        key=settings.COOKIE_NAME,
        value=token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        path="/",
    )
    return UserOut.model_validate(user)


@app.post("/api/auth/login", response_model=UserOut)
def api_login(payload: LoginIn, response: Response, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower().strip()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    token = create_access_token(user.id)
    response.set_cookie(
        key=settings.COOKIE_NAME,
        value=token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        path="/",
    )
    return UserOut.model_validate(user)


@app.post("/api/auth/logout")
def api_logout(response: Response):
    response.delete_cookie(settings.COOKIE_NAME, path="/")
    return {"ok": True}


@app.get("/api/me", response_model=UserOut)
def api_me(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db=db)
    return UserOut.model_validate(user)


@app.post("/api/moods", response_model=MoodOut)
def api_upsert_mood(payload: MoodIn, request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db=db)

    entry = db.query(MoodEntry).filter(
        and_(MoodEntry.user_id == user.id, MoodEntry.checkin_date == payload.checkin_date)
    ).first()

    if entry:
        entry.mood = payload.mood
        entry.anxiety = payload.anxiety
        entry.energy = payload.energy
        entry.note = payload.note
    else:
        entry = MoodEntry(
            user_id=user.id,
            checkin_date=payload.checkin_date,
            mood=payload.mood,
            anxiety=payload.anxiety,
            energy=payload.energy,
            note=payload.note,
        )
        db.add(entry)

    db.commit()
    db.refresh(entry)
    return MoodOut.model_validate(entry)


@app.get("/api/moods/recent", response_model=list[MoodOut])
def api_moods_recent(request: Request, limit: int = 10, db: Session = Depends(get_db)):
    if limit < 1:
        limit = 10
    user = get_current_user(request, db=db)
    rows = (
        db.query(MoodEntry)
        .filter(MoodEntry.user_id == user.id)
        .order_by(MoodEntry.checkin_date.desc())
        .limit(limit)
        .all()
    )
    return [MoodOut.model_validate(r) for r in rows]


@app.get("/api/moods/series", response_model=MoodSeriesOut)
def api_mood_series(request: Request, days: int = 30, db: Session = Depends(get_db)):
    if days < 1:
        days = 30

    user = get_current_user(request, db=db)
    today = dt.date.today()
    start_date = today - dt.timedelta(days=days - 1)

    rows = (
        db.query(MoodEntry)
        .filter(
            MoodEntry.user_id == user.id,
            MoodEntry.checkin_date >= start_date,
            MoodEntry.checkin_date <= today,
        )
        .order_by(MoodEntry.checkin_date.asc())
        .all()
    )

    labels = [r.checkin_date.isoformat() for r in rows]
    mood = [r.mood for r in rows]
    anxiety = [r.anxiety for r in rows]
    energy = [r.energy for r in rows]
    return MoodSeriesOut(labels=labels, mood=mood, anxiety=anxiety, energy=energy)


@app.post("/api/chat", response_model=ChatReplyOut)
async def api_chat(payload: ChatSendIn, request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db=db)

    if payload.session_id is not None:
        session_row = (
            db.query(ChatSession)
            .filter(ChatSession.id == payload.session_id, ChatSession.user_id == user.id)
            .first()
        )
        if not session_row:
            raise HTTPException(status_code=404, detail="Chat session not found")
    else:
        session_row = ChatSession(user_id=user.id)
        db.add(session_row)
        db.commit()
        db.refresh(session_row)

    user_msg = ChatMessage(session_id=session_row.id, role="user", content=payload.message)
    db.add(user_msg)
    db.commit()
    db.refresh(user_msg)

    # Recent mood context (for personalization / insight)
    mood_rows = (
        db.query(MoodEntry)
        .filter(MoodEntry.user_id == user.id)
        .order_by(MoodEntry.checkin_date.desc())
        .limit(7)
        .all()
    )
    recent_moods = [
        {
            "checkin_date": r.checkin_date.isoformat(),
            "mood": r.mood,
            "anxiety": r.anxiety,
            "energy": r.energy,
            "note": r.note,
        }
        for r in mood_rows
    ]

    history_rows = (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session_row.id)
        .order_by(ChatMessage.created_at.asc())
        .limit(12)
        .all()
    )
    history_messages = [{"role": r.role, "content": r.content} for r in history_rows]

    assistant_text = await generate_assistant_reply(
        payload.message,
        user_name=user.name,
        recent_moods=recent_moods,
        history_messages=history_messages,
    )

    assistant_msg = ChatMessage(
        session_id=session_row.id, role="assistant", content=assistant_text
    )
    db.add(assistant_msg)
    db.commit()

    return ChatReplyOut(session_id=session_row.id, assistant_message=assistant_text)


@app.get("/api/chat/history", response_model=ChatHistoryOut)
def api_chat_history(session_id: int, request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db=db)

    session_row = (
        db.query(ChatSession)
        .filter(ChatSession.id == session_id, ChatSession.user_id == user.id)
        .first()
    )
    if not session_row:
        raise HTTPException(status_code=404, detail="Chat session not found")

    rows = (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session_row.id)
        .order_by(ChatMessage.created_at.asc())
        .all()
    )
    return ChatHistoryOut(
        session_id=session_row.id,
        messages=[ChatMessageOut.model_validate(r) for r in rows],
    )


@app.get("/api/insights", response_model=InsightsOut)
async def api_insights(
    request: Request,
    days: int = 30,
    include_ai: bool = False,
    db: Session = Depends(get_db),
):
    user = get_current_user(request, db=db)

    if days < 1:
        days = 30
    today = dt.date.today()
    start_date = today - dt.timedelta(days=days - 1)

    entries = (
        db.query(MoodEntry)
        .filter(MoodEntry.user_id == user.id, MoodEntry.checkin_date >= start_date, MoodEntry.checkin_date <= today)
        .order_by(MoodEntry.checkin_date.asc())
        .all()
    )

    basic = compute_insights(entries, now=today)
    recent_entries = [MoodOut.model_validate(e) for e in basic["recent_mood_entries"]]

    ai_summary = None
    if include_ai:
        recent_moods = [
            {
                "checkin_date": e.checkin_date.isoformat(),
                "mood": e.mood,
                "anxiety": e.anxiety,
                "energy": e.energy,
                "note": e.note,
            }
            for e in entries[-7:]
        ]

        summary_prompt = (
            "Help me interpret my recent mood check-ins. "
            f"Last 7 days averages: mood={basic['avg_mood_last_7_days']}, "
            f"anxiety={basic['avg_anxiety_last_7_days']}, energy={basic['avg_energy_last_7_days']}. "
            f"Trend: {basic['trend']}. "
            "Provide gentle encouragement and 3-5 low-risk coping ideas. "
            "Do not diagnose or provide medical instructions."
        )
        ai_summary = await generate_assistant_reply(
            summary_prompt,
            user_name=user.name,
            recent_moods=recent_moods,
            history_messages=[],
        )

    return InsightsOut(
        avg_mood_last_7_days=basic["avg_mood_last_7_days"],
        avg_anxiety_last_7_days=basic["avg_anxiety_last_7_days"],
        avg_energy_last_7_days=basic["avg_energy_last_7_days"],
        recent_mood_entries=recent_entries,
        ai_summary=ai_summary,
    )

