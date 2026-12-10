import re
from decimal import Decimal,InvalidOperation
from datetime import datetime,date,timedelta,timezone
from functools import wraps
from flask import g,abort

TZ=timezone(timedelta(hours=5))
LABELS={'open':'Ашық','scheduled':'Жоспарланды','resolved':'Өтелді','cancelled':'Тоқтатылды',
        'passed':'Өтті','failed':'Өтпеді','absent':'Қатыспады','closed':'Жабылды',
        'pending':'Растауды күтеді','active':'Белсенді','graduated':'Оқуын аяқтаған','scored':'Баға қойылды'}
class ValidationError(ValueError):pass

def text(value,label,maximum=160,optional=False):
    value=str(value or '').strip()
    if (not optional and not value) or len(value)>maximum:raise ValidationError(f'{label}: 1–{maximum} таңба енгізіңіз.')
    return value

def email(value):
    v=text(value,'Email',160).lower()
    if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',v):raise ValidationError('Email мекенжайын дұрыс енгізіңіз.')
    return v

def number(value,label,minimum=0,maximum=100,integer=False):
    try:
        n=Decimal(str(value))
        if not n.is_finite() or n<minimum or n>maximum or (integer and n!=n.to_integral_value()) or n.as_tuple().exponent < -2:raise InvalidOperation
    except (InvalidOperation,ValueError,TypeError):raise ValidationError(f'{label}: {minimum}–{maximum} аралығындағы дұрыс сан қажет.')
    return int(n) if integer else n

def ident(value):return number(value,'Жазба нөмірі',1,2147483647,True)

def day(value):
    try:return date.fromisoformat(str(value))
    except ValueError:raise ValidationError('Күнді дұрыс енгізіңіз.')

def moment(value):
    try:
        dt=datetime.fromisoformat(str(value))
        if dt.tzinfo:raise ValueError
        return dt.replace(tzinfo=TZ).astimezone(timezone.utc).replace(tzinfo=None)
    except ValueError:raise ValidationError('Күн мен уақытты дұрыс енгізіңіз.')

def now():return datetime.now(timezone.utc).replace(tzinfo=None)
def today():return datetime.now(TZ).date()

def roles(*allowed):
    def deco(fn):
        @wraps(fn)
        def wrapped(*args,**kwargs):
            if not g.user or g.user['role'] not in allowed:abort(403)
            return fn(*args,**kwargs)
        return wrapped
    return deco

def staff():return g.user and g.user['role'] in ('admin','coordinator')
