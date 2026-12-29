"""Bounded workflow proposals. Neither the model nor the parser executes actions."""
import os
import re
from typing import Literal

import httpx
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

ACTIONS = ('ticket', 'notify', 'draft')


class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    condition: Literal['all','delayed']
    steps: list[Literal['ticket','notify','draft']] = Field(min_length=1, max_length=3)

    @field_validator("steps")
    @classmethod
    def ordered(cls, steps):
        if len(set(steps)) != len(steps):
            raise ValueError('Duplicate step')
        return [key for key in ACTIONS if key in steps]


def parse_rules(prompt: str) -> dict:
    text = prompt.casefold()
    groups = {'ticket':r'\b(tickets?|cases?|helpdesk)\b',
              'notify':r'\b(notify|alert|ping|slack|inform|notifications?)\b',
              'draft':r'\b(reply|respond|response|draft)\b'}
    steps = [key for key, pattern in groups.items() if re.search(pattern,text)]
    if not steps or re.search(r"\b(no|not|never|except|without|delete|refund|cancel|skip|don.t)\b",text):
        raise HTTPException(422, 'Use positive instructions such as “For delayed orders, create a ticket and notify logistics.”')
    condition = 'delayed' if re.search(r'\b(delay\w*|late|overdue)\b', text) else 'all'
    return Plan(condition=condition,steps=steps).model_dump()


def cloud(prompt: str) -> dict:
    response = httpx.post('https://api.openai.com/v1/chat/completions',
        headers={'Authorization':'Bearer '+os.environ['CONNECTFLOW_OPENAI_API_KEY']},
        json={'model':os.getenv('OPENAI_MODEL','gpt-4o-mini'),
              'response_format':{'type':'json_object'},
              'messages':[{'role':'system','content':
                  'Return only a JSON object with condition (all or delayed) and steps '
                  '(nonempty list of ticket, notify, draft). Never invent requested actions. '
                  'For unsupported or ambiguous requests return an empty object.'},
                  {'role':'user','content':prompt}]},timeout=12,trust_env=False)
    response.raise_for_status()
    return Plan.model_validate_json(response.json()['choices'][0]['message']['content']).model_dump()


def suggest(prompt: str) -> dict:
    if os.getenv('CONNECTFLOW_OPENAI_API_KEY'):
        try:
            return cloud(prompt) | {'source':'AI proposal'}
        except (httpx.HTTPError, TimeoutError, KeyError, IndexError, TypeError, ValueError, ValidationError):
            return parse_rules(prompt) | {'source':'Local fallback · AI unavailable or invalid'}
    return parse_rules(prompt) | {'source':'Local rules'}
