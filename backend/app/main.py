
from pathlib import Path
from uuid import uuid4
from collections import Counter
from datetime import date, timedelta
import re
import io
import zipfile
import xml.etree.ElementTree as ET

from fastapi import (
    FastAPI,
    Depends,
    HTTPException,
    UploadFile,
    File,
    Form,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from sqlalchemy.orm import Session
from sqlalchemy import select

from .database import Base, engine, get_db
from . import models, schemas
from .security import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user,
)


# --------------------------------------------------
# DATABASE INITIALIZATION
# --------------------------------------------------

Base.metadata.create_all(bind=engine)

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

app = FastAPI(
    title="Job Application Tracker API",
    version="1.0.0",
    description="API for tracking job applications, tasks, documents and JD keywords.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        x.strip()
        for x in __import__("os").getenv(
            "CORS_ORIGINS",
            "http://localhost:3000"
        ).split(",")
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount(
    "/uploads",
    StaticFiles(directory=str(UPLOAD_DIR)),
    name="uploads"
)

STATUSES = {
    "Applied",
    "OA",
    "Interview",
    "Offer",
    "Rejected"
}


# --------------------------------------------------
# ROOT AND HEALTH CHECK
# --------------------------------------------------

@app.get("/")
def root():
    return {
        "message": "Job Application Tracker API",
        "docs": "/docs",
        "health": "/health"
    }


@app.get("/health")
def health():
    return {"status": "ok"}


# --------------------------------------------------
# AUTHENTICATION
# --------------------------------------------------

@app.post(
    "/api/auth/register",
    response_model=schemas.Token,
    status_code=201
)
def register(
    data: schemas.UserCreate,
    db: Session = Depends(get_db)
):
    existing_user = db.scalar(
        select(models.User).where(
            models.User.email == data.email
        )
    )

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    user = models.User(
        name=data.name,
        email=data.email,
        hashed_password=hash_password(data.password)
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return {
        "access_token": create_access_token(str(user.id)),
        "user": user
    }


@app.post(
    "/api/auth/login",
    response_model=schemas.Token
)
def login(
    data: schemas.LoginIn,
    db: Session = Depends(get_db)
):
    user = db.scalar(
        select(models.User).where(
            models.User.email == data.email
        )
    )

    if not user or not verify_password(
        data.password,
        user.hashed_password
    ):
        raise HTTPException(
            status_code=401,
            detail="Incorrect email or password"
        )

    return {
        "access_token": create_access_token(str(user.id)),
        "user": user
    }


@app.get(
    "/api/auth/me",
    response_model=schemas.UserOut
)
def me(user=Depends(get_current_user)):
    return user


# --------------------------------------------------
# JOB APPLICATION MANAGEMENT
# --------------------------------------------------

@app.get(
    "/api/applications",
    response_model=list[schemas.ApplicationOut]
)
def list_applications(
    status: str | None = None,
    search: str | None = None,
    db: Session = Depends(get_db),
    user=Depends(get_current_user)
):
    query = select(models.Application).where(
        models.Application.user_id == user.id
    )

    if status:
        query = query.where(
            models.Application.status == status
        )

    if search:
        query = query.where(
            (models.Application.company.ilike(f"%{search}%"))
            |
            (models.Application.role.ilike(f"%{search}%"))
        )

    return db.scalars(
        query.order_by(
            models.Application.created_at.desc()
        )
    ).all()


@app.post(
    "/api/applications",
    response_model=schemas.ApplicationOut,
    status_code=201
)
def create_application(
    data: schemas.ApplicationIn,
    db: Session = Depends(get_db),
    user=Depends(get_current_user)
):
    if data.status not in STATUSES:
        raise HTTPException(
            status_code=422,
            detail="Invalid application status"
        )

    item = models.Application(
        **data.model_dump(),
        user_id=user.id
    )

    db.add(item)
    db.flush()

    db.add(
        models.StageHistory(
            application_id=item.id,
            new_status=item.status
        )
    )

    db.commit()
    db.refresh(item)

    return item


@app.get(
    "/api/applications/{app_id}",
    response_model=schemas.ApplicationOut
)
def get_application(
    app_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user)
):
    item = db.scalar(
        select(models.Application).where(
            models.Application.id == app_id,
            models.Application.user_id == user.id
        )
    )

    if not item:
        raise HTTPException(
            status_code=404,
            detail="Application not found"
        )

    return item


@app.put(
    "/api/applications/{app_id}",
    response_model=schemas.ApplicationOut
)
def update_application(
    app_id: int,
    data: schemas.ApplicationIn,
    db: Session = Depends(get_db),
    user=Depends(get_current_user)
):
    item = db.scalar(
        select(models.Application).where(
            models.Application.id == app_id,
            models.Application.user_id == user.id
        )
    )

    if not item:
        raise HTTPException(
            status_code=404,
            detail="Application not found"
        )

    if data.status not in STATUSES:
        raise HTTPException(
            status_code=422,
            detail="Invalid application status"
        )

    old_status = item.status

    for key, value in data.model_dump().items():
        setattr(item, key, value)

    if old_status != item.status:
        db.add(
            models.StageHistory(
                application_id=item.id,
                old_status=old_status,
                new_status=item.status
            )
        )

    db.commit()
    db.refresh(item)

    return item


@app.delete(
    "/api/applications/{app_id}",
    status_code=204
)
def delete_application(
    app_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user)
):
    item = db.scalar(
        select(models.Application).where(
            models.Application.id == app_id,
            models.Application.user_id == user.id
        )
    )

    if not item:
        raise HTTPException(
            status_code=404,
            detail="Application not found"
        )

    db.delete(item)
    db.commit()


# --------------------------------------------------
# TASK MANAGEMENT
# --------------------------------------------------

@app.get(
    "/api/tasks",
    response_model=list[schemas.TaskOut]
)
def list_tasks(
    db: Session = Depends(get_db),
    user=Depends(get_current_user)
):
    return db.scalars(
        select(models.Task)
        .where(models.Task.user_id == user.id)
        .order_by(models.Task.due_date)
    ).all()


@app.post(
    "/api/tasks",
    response_model=schemas.TaskOut,
    status_code=201
)
def create_task(
    data: schemas.TaskIn,
    db: Session = Depends(get_db),
    user=Depends(get_current_user)
):
    if data.application_id:
        application = db.scalar(
            select(models.Application).where(
                models.Application.id == data.application_id,
                models.Application.user_id == user.id
            )
        )

        if not application:
            raise HTTPException(
                status_code=404,
                detail="Application not found"
            )

    task = models.Task(
        **data.model_dump(),
        user_id=user.id
    )

    db.add(task)
    db.commit()
    db.refresh(task)

    return task


@app.patch(
    "/api/tasks/{task_id}/complete",
    response_model=schemas.TaskOut
)
def complete_task(
    task_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user)
):
    task = db.scalar(
        select(models.Task).where(
            models.Task.id == task_id,
            models.Task.user_id == user.id
        )
    )

    if not task:
        raise HTTPException(
            status_code=404,
            detail="Task not found"
        )

    task.completed = not task.completed

    db.commit()
    db.refresh(task)

    return task


@app.delete(
    "/api/tasks/{task_id}",
    status_code=204
)
def delete_task(
    task_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user)
):
    task = db.scalar(
        select(models.Task).where(
            models.Task.id == task_id,
            models.Task.user_id == user.id
        )
    )

    if not task:
        raise HTTPException(
            status_code=404,
            detail="Task not found"
        )

    db.delete(task)
    db.commit()


# --------------------------------------------------
# RECRUITER CONTACT MANAGEMENT
# --------------------------------------------------

@app.get(
    "/api/applications/{app_id}/contacts",
    response_model=list[schemas.ContactOut]
)
def contacts(
    app_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user)
):
    owned = db.scalar(
        select(models.Application).where(
            models.Application.id == app_id,
            models.Application.user_id == user.id
        )
    )

    if not owned:
        raise HTTPException(
            status_code=404,
            detail="Application not found"
        )

    return db.scalars(
        select(models.Contact).where(
            models.Contact.application_id == app_id
        )
    ).all()


@app.post(
    "/api/applications/{app_id}/contacts",
    response_model=schemas.ContactOut,
    status_code=201
)
def add_contact(
    app_id: int,
    data: schemas.ContactIn,
    db: Session = Depends(get_db),
    user=Depends(get_current_user)
):
    owned = db.scalar(
        select(models.Application).where(
            models.Application.id == app_id,
            models.Application.user_id == user.id
        )
    )

    if not owned:
        raise HTTPException(
            status_code=404,
            detail="Application not found"
        )

    item = models.Contact(
        **data.model_dump(),
        application_id=app_id
    )

    db.add(item)
    db.commit()
    db.refresh(item)

    return item


# --------------------------------------------------
# DOCUMENT UPLOAD
# --------------------------------------------------

@app.post(
    "/api/applications/{app_id}/documents",
    status_code=201
)
async def upload_document(
    app_id: int,
    file: UploadFile = File(...),
    document_type: str = Form("Resume"),
    db: Session = Depends(get_db),
    user=Depends(get_current_user)
):
    owned = db.scalar(
        select(models.Application).where(
            models.Application.id == app_id,
            models.Application.user_id == user.id
        )
    )

    if not owned:
        raise HTTPException(
            status_code=404,
            detail="Application not found"
        )

    ext = Path(file.filename or "").suffix.lower()

    if ext not in {".pdf", ".docx", ".doc", ".txt"}:
        raise HTTPException(
            status_code=415,
            detail="Only PDF, DOCX, DOC and TXT files are accepted"
        )

    if document_type not in {"Resume", "Cover Letter", "Other"}:
        raise HTTPException(
            status_code=422,
            detail="Invalid document type"
        )

    content = await file.read()

    if len(content) > 8 * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail="File exceeds 8 MB limit"
        )

    stored = f"{uuid4().hex}{ext}"

    (UPLOAD_DIR / stored).write_bytes(content)

    doc = models.Document(
        application_id=app_id,
        filename=file.filename or stored,
        stored_name=stored,
        document_type=document_type
    )

    db.add(doc)
    db.commit()
    db.refresh(doc)

    return {
        "id": doc.id,
        "filename": doc.filename,
        "document_type": doc.document_type,
        "url": f"/uploads/{stored}"
    }


# --------------------------------------------------
# ANALYTICS
# --------------------------------------------------

@app.get("/api/analytics")
def analytics(
    db: Session = Depends(get_db),
    user=Depends(get_current_user)
):
    applications = db.scalars(
        select(models.Application).where(
            models.Application.user_id == user.id
        )
    ).all()

    counts = Counter(
        application.status
        for application in applications
    )

    total = len(applications)

    responded = sum(
        counts[status]
        for status in ["OA", "Interview", "Offer", "Rejected"]
    )

    return {
        "total": total,
        "applied": counts["Applied"],
        "oa": counts["OA"],
        "interview": counts["Interview"],
        "offers": counts["Offer"],
        "rejected": counts["Rejected"],
        "response_rate": round(
            responded / total * 100, 1
        ) if total else 0,
        "offer_rate": round(
            counts["Offer"] / total * 100, 1
        ) if total else 0,
        "funnel": [
            {"stage": status, "count": counts[status]}
            for status in [
                "Applied",
                "OA",
                "Interview",
                "Offer",
                "Rejected"
            ]
        ]
    }


# --------------------------------------------------
# NLP / JOB DESCRIPTION KEYWORD EXTRACTION
# --------------------------------------------------

STOPWORDS = set(
    """
    about above after again against all am an and any are as at be
    because been before being below between both but by can could
    did do does doing down during each few for from further had has
    have having he her here hers herself him himself his how i if
    in into is it its itself just me more most my myself no nor not
    of off on once only or other our ours ourselves out over own
    same she should so some such than that the their theirs them
    themselves then there these they this those through to too
    under until up very was we were what when where which while who
    whom why will with would you your yours yourself yourselves
    role responsibilities requirements experience skills including
    knowledge work team strong preferred required using
    """.split()
)


def extract_keywords(text: str):
    words = re.findall(
        r"[A-Za-z][A-Za-z0-9+#.-]{1,}",
        text.lower()
    )

    counts = Counter(
        word for word in words
        if word not in STOPWORDS and len(word) > 2
    )

    return [
        word
        for word, _ in counts.most_common(30)
    ]


@app.post("/api/keywords/analyze")
def analyze_keywords(
    payload: dict,
    user=Depends(get_current_user)
):
    jd = str(payload.get("job_description", ""))
    resume = str(payload.get("resume_text", ""))

    if len(jd.strip()) < 20:
        raise HTTPException(
            status_code=422,
            detail="Provide a longer job description"
        )

    keywords = extract_keywords(jd)

    resume_words = (
        set(extract_keywords(resume))
        if resume.strip()
        else set()
    )

    matched = [
        keyword
        for keyword in keywords
        if keyword in resume_words
    ]

    missing = [
        keyword
        for keyword in keywords
        if keyword not in resume_words
    ]

    return {
        "keywords": keywords,
        "matched": matched,
        "missing": missing,
        "match_percentage": round(
            len(matched) / len(keywords) * 100
        ) if keywords else 0,
        "note": (
            "Keyword overlap is an aid for tailoring, "
            "not an ATS score. Only add skills you genuinely have."
        )
    }


# --------------------------------------------------
# DOCX TEXT EXTRACTION WITHOUT PYTHON-DOCX OR LXML
# --------------------------------------------------

def extract_docx_text(content: bytes) -> str:
    """
    Extract text from a DOCX file using Python's
    built-in ZIP and XML libraries.

    Does not require python-docx or lxml.
    """

    try:
        with zipfile.ZipFile(io.BytesIO(content)) as docx_file:

            if "word/document.xml" not in docx_file.namelist():
                raise ValueError("Invalid DOCX document")

            xml_content = docx_file.read(
                "word/document.xml"
            )

        root = ET.fromstring(xml_content)

        namespaces = {
            "w": (
                "http://schemas.openxmlformats.org/"
                "wordprocessingml/2006/main"
            )
        }

        paragraphs = root.findall(
            ".//w:p",
            namespaces
        )

        extracted_paragraphs = []

        for paragraph in paragraphs:

            parts = []

            for node in paragraph.iter():

                if node.tag.endswith("}t"):
                    parts.append(node.text or "")

                elif node.tag.endswith("}tab"):
                    parts.append("\t")

                elif node.tag.endswith("}br"):
                    parts.append("\n")

            paragraph_text = "".join(parts).strip()

            if paragraph_text:
                extracted_paragraphs.append(paragraph_text)

        return "\n".join(extracted_paragraphs)

    except (zipfile.BadZipFile, ET.ParseError, KeyError) as exc:
        raise ValueError("Could not read DOCX file") from exc


# --------------------------------------------------
# RESUME TEXT EXTRACTION
# --------------------------------------------------

@app.post("/api/keywords/extract-resume")
async def extract_resume(
    file: UploadFile = File(...),
    user=Depends(get_current_user)
):
    content = await file.read()

    if len(content) > 8 * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail="File exceeds 8 MB limit"
        )

    name = (file.filename or "").lower()

    try:

        if name.endswith(".pdf"):
            raise HTTPException(
                status_code=501,
                detail=(
                    "PDF text extraction is temporarily unavailable on this system. "
                    "Please upload a DOCX or TXT resume instead."
                )
            )

        elif name.endswith(".docx"):

            text = extract_docx_text(content)

        elif name.endswith(".txt"):

            text = content.decode(
                "utf-8",
                errors="replace"
            )

        else:
            raise HTTPException(
                status_code=415,
                detail="Upload a PDF, DOCX or TXT resume"
            )

    except HTTPException:
        raise

    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Could not read this document"
        )

    except Exception:
        raise HTTPException(
            status_code=400,
            detail="Could not read this document"
        )

    return {
        "text": text[:30000],
        "keywords": extract_keywords(text)
    }


# --------------------------------------------------
# REMINDERS
# --------------------------------------------------

@app.get("/api/reminders")
def reminders(
    db: Session = Depends(get_db),
    user=Depends(get_current_user)
):
    today = date.today()
    until = today + timedelta(days=7)

    tasks = db.scalars(
        select(models.Task).where(
            models.Task.user_id == user.id,
            models.Task.completed == False,
            models.Task.due_date <= until
        ).order_by(
            models.Task.due_date
        )
    ).all()

    return [
        {
            "id": task.id,
            "title": task.title,
            "due_date": task.due_date,
            "priority": task.priority,
            "overdue": bool(
                task.due_date and task.due_date < today
            )
        }
        for task in tasks
    ]
