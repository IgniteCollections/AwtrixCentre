"""Read only display metadata, without keeping a second copy of HA states."""
import json
import re

# Bound each rendered response. Never insert browser input into HA templates.
PAGE = 500
DIRECTORY = """
{% set items = states | list %}
[{{ items | count }}, [
{% for s in items[START:END] %}
{% set e = s.entity_id %}
{% set d = device_id(e) %}
{{ [e, s.name, area_id(e), area_name(e), d,
    (device_attr(d,'name_by_user') or device_attr(d,'name')) if d else none]
    | to_json }}{{ ',' if not loop.last }}
{% endfor %}
]]
"""


def directory(fetch):
    rows = {}
    for offset in range(0, 20000, PAGE):
        query = DIRECTORY.replace('START', str(offset)).replace('END', str(offset + PAGE))
        count, page = json.loads(fetch(query))
        for key, name, area, room, device, label in page:
            rows[key] = dict(id=key, name=name, area=area, room=room,
                             device=device, label=label)
        if offset + PAGE >= count:
            return list(rows.values())
    raise ValueError('目录过大')


def suggest(state, path=''):
    """Use units from the selected quantity only. AWTRIX 2 accepts ASCII."""
    from .entity import icon_name
    attrs = state.get('attributes', {})
    unit = attrs.get('unit_of_measurement') or ''
    kind = attrs.get('device_class')
    if path:
        field = path.lstrip('/')
        unit, kind = '', None
        if field in ('temperature', 'current_temperature', 'target_temp_high', 'target_temp_low'):
            kind, unit = 'temperature', attrs.get('temperature_unit') or ''
        elif field in ('humidity', 'current_humidity', 'target_humidity', 'battery_level', 'percentage'):
            kind, unit = ('battery' if field == 'battery_level' else 'humidity' if 'humidity' in field else None), '%'
        elif field == 'pressure':
            unit = attrs.get('pressure_unit', '')
        elif field == 'wind_speed':
            unit = attrs.get('wind_speed_unit', '')
    unit = str(unit or '').translate(str.maketrans({'°':'', 'µ':'u', 'μ':'u', '³':'3', '²':'2', '℃':'C','℉':'F'}))
    if not re.fullmatch(r'[a-zA-Z0-9%./ -]{0,12}', unit):
        unit = ''
    icon = icon_name({'entity':state['entity_id']}, {'attributes':dict(device_class=kind, unit_of_measurement=unit)})
    if unit in ('C','F','K') and icon == 'home':
        icon = 'temperature'
    decimals = None
    if unit:
        if kind == 'temperature' or unit in ('C','F','K','W','V','km/h','m/s'):
            decimals = 1
        elif unit in ('%', 'ppm','lx','rpm'):
            decimals = 0
        elif unit in ('kWh','kW','A','m3'):
            decimals = 2
    return dict(unit=unit, decimals=decimals, icon=icon)
