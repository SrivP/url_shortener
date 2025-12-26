import random
import string
from datetime import datetime

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel
from sqlalchemy import Column, DateTime, Integer, String, create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import Session, sessionmaker

# init fastapi app
app = FastAPI()

# setup CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],  # React's default port
    allow_credentials=True,
    allow_methods=["*"],  # Allow all methods (GET, POST, etc.)
    allow_headers=["*"],  # Allow all headers
)

engine = create_engine("sqlite:///./urls.db", connect_args={"check_same_thread": False}) # init db

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine) # start up a "convo" with the server, basically making a session to establish communication with the db

Base = declarative_base() # not sure what this is for?


# Defining our db model
class URLModel(Base):
    __tablename__ = "urls"
    id = Column(Integer, primary_key=True, index=True)
    og_url = Column(String(2048), nullable = False)
    short_code = Column(String(10), unique=True, index=True, nullable = False)
    clicks = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)

    def __str__(self):
        return f"URLModel(id={self.id}, og_url={self.og_url}, short_code={self.short_code}, clicks={self.clicks}, created_at={self.created_at})"

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# actually creating data tables in the db
Base.metadata.create_all(bind=engine)
print('DB Tables Created!')

# pydantic model definition, for url responses
class URLCreate(BaseModel):
    url: str

class URLResponse(BaseModel):
    short_code: str
    short_url: str
    og_url: str

class URLStats(BaseModel):
    short_code: str
    og_url: str
    clicks: int
    created_at: datetime

# short code generator + checks if the code already exists
def generate_short_code(db : Session, length = 6):
    char_list = string.ascii_letters + string.digits
    while True:
        code = ''.join(random.choices(char_list, k=length))
        if not db.query(URLModel).filter(URLModel.short_code == code).first():
            return code



# homepage
@app.get("/")
def read_root():
    return {"Hello": "World"}

# shortening api fuction
@app.post("/api/shorten", response_model=URLResponse)
def create_short_url(url_data: URLCreate, db: Session = Depends(get_db)):
    og_url = url_data.url
    if (not og_url.startswith(('http://', 'https://'))):
        raise HTTPException(status_code=400, detail="URL must start with http:// or https://")

    # finds if the entered url already exists
    previous_entry = db.query(URLModel).filter(URLModel.og_url == og_url).first()
    if (previous_entry):
        return URLResponse(
            short_code=str(previous_entry.short_code),
            short_url=f"http://localhost:8000/{previous_entry.short_code}",
            og_url=og_url
        )

    # generates short code
    short_code = generate_short_code(db)

    new_url = URLModel(
        short_code = short_code,
        og_url = og_url
    )

    db.add(new_url)
    db.commit()
    db.refresh(new_url)

    return URLResponse(
        short_code = short_code,
        short_url=f"http://localhost:8000/{short_code}",
        og_url = og_url
    )

# return stats regarding a specic url
@app.get("/stats/{short_code}", response_model=URLStats)
def get_url_stats(short_code: str, db: Session = Depends(get_db)):
    url_entry = db.query(URLModel).filter(URLModel.short_code == short_code).first()

    if not url_entry:
        raise HTTPException(status_code=404, detail="Short URL not found")

    return URLStats(
        short_code= str(url_entry.short_code),
        og_url=str(url_entry.og_url),
        clicks = url_entry.clicks,
        created_at= url_entry.created_at
    )


# redirect function
@app.get("/{short_code}")
def redirect_to_url(short_code : str, db = Depends(get_db)):
    url_entry = db.query(URLModel).filter(URLModel.short_code == short_code).first()
    if not url_entry:
        raise HTTPException(status_code=404, detail="Short URL not found")

    url_entry.clicks += 1
    db.commit()
    print(url_entry.og_url)
    return f"Here's the og url!: ${url_entry.og_url}"
