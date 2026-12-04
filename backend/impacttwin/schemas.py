from typing import Literal
from pydantic import BaseModel,Field
class CampaignCreate(BaseModel):
    name:str=Field(min_length=3,max_length=160)
    change_types:list[Literal["link_failure","ospf_cost_change","link_restore"]]=Field(min_length=1)
    repetitions:int=Field(default=1,ge=1,le=10)
    max_attempts:int=Field(default=30,ge=1,le=1000)
    traffic_profile:Literal["light","mixed","stress"]="mixed"
    seed:int=Field(default=42,ge=0,le=2147483647)
