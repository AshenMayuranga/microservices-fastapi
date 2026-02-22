from pydantic import BaseModel
from typing import Optional

class Course(BaseModel):
    id: int
    title: str
    description: str
    duration: int  # weeks

class CourseCreate(BaseModel):
    title: str
    description: str
    duration: int

class CourseUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    duration: Optional[int] = None