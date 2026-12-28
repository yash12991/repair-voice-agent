from typing import Literal
from pydantic import BaseModel, Field

class Details(BaseModel):
    appliance_problem: str | None = None
    address_landmark: str | None = None
    preferred_time_text: str | None = None
    preferred_slot: str | None = Field(default=None, description='Only an explicit exact time in HH:MM 24-hour format, otherwise null')
    urgent: bool = False
    cannot_attend: bool = False
    do_not_call: bool = False
    customer_question: str | None = None
    language: Literal['en', 'hi', 'mixed', 'unknown'] = 'unknown'
