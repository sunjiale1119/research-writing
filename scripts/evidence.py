"""Verify only explicit materials. Never open paths from an audit."""
from __future__ import annotations
import hashlib
from pathlib import Path
import re
import quality

def sha(value):
    return hashlib.sha256(value.encode('utf8')).hexdigest()

def source_set(paths):
    values=set()
    for p in paths or []:
        if not p.is_file():raise ValueError('来源文件不存在 '+p.name)
        h=hashlib.sha256()
        with p.open('rb') as f:
            for chunk in iter(lambda:f.read(262144),b''):h.update(chunk)
        values.add(h.hexdigest())
    return values

def check_one(entry,content,sources,field,legacy=False):
    if not isinstance(entry,dict):return 'missing'
    claims=entry.get('claims')
    if not isinstance(claims,list) or not claims:return 'missing_claims'
    expected=entry.get('document_hash' if legacy else 'sha256')
    if expected!=sha(content) and not (legacy and expected==sha(content+'\n')):return 'stale_document'
    ids=set()
    for claim in claims:
        if not isinstance(claim,dict) or not claim.get('id') or claim['id'] in ids:return 'invalid_ids'
        ids.add(claim['id'])
        if not all(isinstance(claim.get(k),str) and claim[k].strip() for k in ('text','location','claim_type')):return 'missing_locator'
        if claim['text'] not in content:return 'claim_not_in_field'
        if not legacy and claim['location'].split(':',1)[0]!=field:return 'field_mismatch'
        if claim.get('verdict')!='VERIFIED':return 'requires_review'
        refs=claim.get('source_refs')
        if not isinstance(refs,list) or not refs:return 'missing_refs'
        for ref in refs:
            if not isinstance(ref,dict) or ref.get('source_sha256') not in sources:return 'stale_source'
            if not all(isinstance(ref.get(k),str) and ref[k].strip() for k in ('id','source_pointer','locator','support_note')):
                return 'missing_locator'
    return 'bound'

def verify(data,sources,fields,current):
    if not data:return {f:'missing' for f in fields}
    if data.get('schema_version')=='rw-claim-audit/v1':
        if len(fields)!=1:return {f:'needs_field_ledger' for f in fields}
        f=fields[0]
        return {f:check_one(data,current.get(f,''),sources,f,True)}
    if data.get('schema_version')!='rw-field-audit/v2' or not isinstance(data.get('fields'),dict):
        return {f:'invalid' for f in fields}
    return {f:check_one(data['fields'].get(f),current.get(f,''),sources,f) for f in fields}

def classify_unit(anchor,seen,context):
    if anchor.unit in seen:return 'same_unit'
    pair=set(seen)|{anchor.unit}
    if pair=={'percentage_points','percent'} and re.search(r'标准差|百分点差|绝对差|比例差|rate difference|standard deviation',context,re.I):
        return 'check_percent_scale'
    if pair=={'article','record'} and re.search(r'检索|去重|筛选|来源|检出|screening|search|retrieved',context,re.I):
        return 'check_screening_stage'
    return 'unit_conflict'

def resolved(row,audit,current,states):
    # Only a verified exact local clause plus an explicit, source-linked reconciliation.
    f=row['field']
    if row['reason'] not in ('check_percent_scale','check_screening_stage') or states.get(f)!='bound':return False
    if not audit or audit.get('schema_version')!='rw-field-audit/v2':return False
    for claim in audit['fields'][f]['claims']:
        for v in claim.get('unit_review',[]):
            if not isinstance(v,dict):continue
            if (v.get('number')==row['number'] and v.get('reason')==row['reason'] and
                v.get('unit')==row['unit'] and (v.get('note') or '').strip() and
                row['clause'] in claim['text'] and row['clause'] in current.get(f,'') and
                v.get('source_sha256') in {z['source_sha256'] for z in claim['source_refs']}):
                return True
    return False
