"""Read local rectangular data. No Excel automation, macros, formulas or network."""
from __future__ import annotations
import csv,io,zipfile,posixpath,re,hashlib,math
from decimal import Decimal,InvalidOperation
from collections import Counter
from pathlib import Path
import materials
TYPES={'.csv','.tsv','.xlsx'}
MISSING={'','na','n/a','null','nan'}
LIMIT=2_000_000

def numeric(x):
    if len(x)>80 or not re.fullmatch(r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][+-]?\d+)?',x):
        return None
    try:
        d=Decimal(x)
        if d.is_finite() and abs(d.adjusted())<=120:return d
    except (InvalidOperation, ValueError, OverflowError):
        pass
    return None

def _sheet(raw,sheet,meta):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if len(z.namelist())>3000 or sum(x.file_size for x in z.infolist())>80<<20:
            raise ValueError("工作簿展开过大，请另存为单表 CSV")
        def tree(path):
            if path not in z.namelist():raise ValueError('XLSX 缺少 '+path)
            return materials.safe_xml(z.read(path))
        book=tree('xl/workbook.xml')
        rel={r.get('Id'):r.get('Target','') for r in tree('xl/_rels/workbook.xml.rels')
             if r.get('TargetMode')!='External' and r.get('Type','').endswith('/worksheet')}
        names={n.get('name'):n for n in book.findall('sheets/sheet')}
        meta['sheets']=list(names)
        if not sheet and len(names)!=1:
            raise ValueError('多表工作簿需要明确 --sheet，可选 '+str(list(names)))
        name=sheet or next(iter(names))
        if name not in names:raise ValueError('找不到工作表 '+name)
        meta['sheet']=name
        node=names[name]
        if node.get('state','visible')!='visible' and not sheet:raise ValueError('请显式指定隐藏工作表名称')
        rid=next((v for k,v in node.attrib.items() if k.endswith('}id')),None)
        target=rel.get(rid,'')
        path=posixpath.normpath(posixpath.join('xl',target)).lstrip('/')
        if not path.startswith('xl/worksheets/'):raise ValueError("只读内部工作表")
        shared=[]
        if 'xl/sharedStrings.xml' in z.namelist():
            shared=[''.join(n.text or '' for n in cell.iter('t')) for cell in tree('xl/sharedStrings.xml').findall('si')]
        data=tree(path)
        if data.find('mergeCells') is not None:raise ValueError('存在合并单元格，请提供单行字段名和矩形数据区')
        rows=[];wid=0
        for row in data.findall('sheetData/row'):
            values={}
            for cell in row.findall('c'):
                match=re.fullmatch(r'([A-Z]{1,3})[1-9]\d*',cell.get('r',''))
                if not match:raise ValueError('缺少单元格坐标')
                ix=0
                for letter in match[1]:ix=ix*26+ord(letter)-64
                if ix>2048 or ix in values:raise ValueError('列坐标超限或重复')
                if cell.find('f') is not None or cell.get('t')=='e':
                    raise ValueError('发现公式或错误单元格 '+cell.get('r')+'，请核实结果后导出值表')
                v=cell.findtext('v','')
                if cell.get('t')=='inlineStr':v=''.join(n.text or '' for n in cell.iter('t'))
                if cell.get('t')=='s':
                    if not v.isdigit() or int(v)>=len(shared):raise ValueError('共享字符串索引无效')
                    v=shared[int(v)]
                values[ix]=v
                if v.strip():wid=max(wid,ix)
            rows.append(values)
        if len(rows)*max(wid,1)>LIMIT:raise ValueError('请拆分过大的工作表')
        meta['warnings'].append('按单元格原值读取，含隐藏行。日期序号、百分数、单位和自定义显示格式请对照工作簿核实。')
        return [[rec.get(i,'') for i in range(1,wid+1)] for rec in rows]

def read(path,sheet=None,encoding=None,delimiter=None,missing=None,preview=0):
    path=Path(path)
    if path.suffix.lower() not in TYPES or not path.is_file() or path.stat().st_size>materials.MAX_BYTES:
        raise ValueError('请提供 40 MiB 内的 CSV、TSV 或 XLSX')
    raw=path.read_bytes()
    meta=dict(filename=path.name,format=path.suffix.lower()[1:],sha256=hashlib.sha256(raw).hexdigest(),
              warnings=[],available=['data'],metadata={},language='unknown',abstract_language='unknown',
              stage='原始表格',structure='数据表',domain='general',discipline='未确定',sections=[],clues=[])
    if meta['format']=='xlsx':
        rows=_sheet(raw,sheet,meta)
    else:
        if sheet:raise ValueError('--sheet 只用于 XLSX')
        for enc in ([encoding] if encoding else (['utf-16'] if raw.startswith((b'\xff\xfe',b'\xfe\xff')) else ['utf-8-sig','gb18030'])):
            try:
                text=raw.decode(enc);break
            except UnicodeDecodeError:continue
        else:raise ValueError('无法确定文本编码，请另存为 UTF-8 或指定 --encoding')
        if '\x00' in text:raise ValueError('不支持二进制数据')
        if not delimiter:
            try:delimiter=csv.Sniffer().sniff(text[:32768],delimiters=',\t;|').delimiter
            except csv.Error:delimiter='\t' if meta['format']=='tsv' else ','
        if delimiter not in (',',';','|','\t'):raise ValueError('分隔符需为逗号、分号、制表符或竖线')
        meta.update(encoding=enc,delimiter=delimiter)
        if enc=='gb18030':meta['warnings'].append('自动尝试 GB18030，请确认字段名。')
        rows=[]
        try:
            cells=0
            for row in csv.reader(io.StringIO(text,newline=''),delimiter=delimiter,strict=True):
                cells+=max(1,len(row))
                if cells>LIMIT:raise ValueError('表格超出两百万单元格，请分批处理')
                rows.append(row)
        except csv.Error as e:raise ValueError('CSV 引号或字段长度异常 '+str(e)) from e
    cleaned=[]
    for n,row in enumerate(rows,1):
        row=tuple(x.strip() for x in row)
        if not any(row):continue
        if cleaned and len(row)!=len(cleaned[0]):raise ValueError(f'第 {n} 条逻辑记录列数与表头不同')
        cleaned.append(row)
    if len(cleaned)<2:raise ValueError('表格需要表头和观测值')
    header=cleaned[0]
    if '' in header or len(set(header))!=len(header) or any(len(x)>180 or '\n' in x for x in header):
        raise ValueError('列名须唯一、非空、单行且不超过 180 字符')
    if len(header)>2048:raise ValueError('列数超限')
    null=MISSING if missing is None else {''}|{x.casefold() for x in missing}
    values=[tuple(None if x.casefold() in null else x for x in r) for r in cleaned[1:]]
    n=len(values);columns=[]
    for i,name in enumerate(header):
        v=[r[i] for r in values if r[i] is not None];counts=Counter(v)
        nums=[numeric(x) for x in counts];isnum=bool(v) and None not in nums
        typ='empty' if not v else 'numeric' if isnum else 'mixed' if any(x is not None for x in nums) else 'text'
        c=dict(name=name,kind=typ,observed=len(v),missing=n-len(v),unique=len(counts))
        if isnum:c.update(minimum=str(min(nums)),maximum=str(max(nums)))
        c['candidate_roles']=[]
        if len(counts)==n:c['candidate_roles'].append('可能是标识或连续测量')
        if 2<=len(counts)<=min(20,max(n//2,2)):c['candidate_roles'].append('分组候选')
        if len(counts)==2:c['candidate_roles'].append('二值候选')
        if isnum and len(counts)>2:c['candidate_roles'].append('数值候选')
        if preview and len(counts)<=12:c['levels']=list(counts)
        columns.append(c)
    meta.update(rows=n,column_count=len(header),columns=columns,empty_rows_skipped=len(rows)-len(cleaned),
        missing_tokens=sorted(null),missing_cells=sum(c['missing'] for c in columns),duplicate_rows=n-len(set(values)),
        interpretation='仅为字段特征。编码、观察单位、组别方向和独立性需结合数据字典或研究记录确认。')
    if preview:
        if not 1<=preview<=20:raise ValueError('--preview 支持 1 至 20 行')
        meta['preview']=values[:preview]
    return meta,header,values
