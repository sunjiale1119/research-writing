"""Descriptive analysis for a chosen endpoint. All claims are traceable to raw counts or sums."""
from __future__ import annotations
from collections import defaultdict,Counter
from decimal import Decimal,localcontext,ROUND_HALF_UP
import statistics as stats
import re,json
import library as db
import tablefile
import template

def args(op):
    from pathlib import Path
    op.add_argument('--input',type=Path,required=True)
    op.add_argument('--sheet')
    op.add_argument('--encoding',choices=['utf-8-sig','utf-16','gb18030','cp1252'])
    op.add_argument('--delimiter',choices=[',',';','|','\t'])
    op.add_argument('--missing',action='append',help='可重复，替代默认缺失码，空白仍算缺失')
    op.add_argument('--preview',type=int,default=0)
    op.add_argument('--row-key')
    op.add_argument('--outcome')
    op.add_argument('--event',help='要计数的事件值，未给出时要求结局为数值')
    op.add_argument('--group',help='比较因素')
    op.add_argument('--strata',action='append',default=[],help='分层因素，可重复')
    op.add_argument('--contrast',nargs=2,metavar=('LEFT','RIGHT'),help='在各层计算前一组减后一组')
    op.add_argument('--verify',type=Path,help='将本命令产出的 Word 工作稿与从原表重算的结果比对')
    op.add_argument('--word',action='store_true',help='输出描述性工作稿。搭配 --figures --contrast 可另存图文结果稿')
    op.add_argument('--model',choices=['logistic','factorial'],help='二分类逻辑回归或两因素均值模型')
    op.add_argument('--design',choices=['exploratory','independent','paired','repeated','clustered'],
                    help='推断必须明确工作假设。exploratory 仅作假设性对照')
    op.add_argument('--labels',type=Path,help='字段名称、水平翻译和次序的 JSON')
    op.add_argument('--figures',action='store_true',help='使用全表绘制 PNG 与 SVG，附图注与底表')
    op.add_argument('--paper',type=Path,help='用已核实的文稿 JSON、计算结果和图生成完整 Word 稿')
    op.add_argument('--digits',type=int,default=2)
    op.add_argument('--unit',help='仅在字典已确认时填写测量单位')

def display(x):
    return re.sub(r'[\x00-\x1f]', ' ', str(x)).replace('{','｛').replace('}','｝').replace('\n',' ').replace('\r',' ').replace('\t',' ').replace('|','／').replace('<','＜').replace('>','＞')[:120]

def analyze(opts,folder,root,trace):
    advanced=opts.model or opts.design or opts.figures or opts.labels or opts.paper
    if advanced and not opts.outcome:raise ValueError('分析或绘图需指定 --outcome')
    if opts.paper and not opts.figures:raise ValueError('图文稿需同时传 --figures')
    if opts.design and not opts.model and not opts.figures:raise ValueError('--design 用于建模或绘图')
    profile,keys,rows=tablefile.read(opts.input,opts.sheet,opts.encoding,opts.delimiter,opts.missing,opts.preview)
    if profile['sha256']!=next(v['sha256'] for v in trace['inputs'] if v['name']==opts.input.name):
        raise ValueError('读取期间数据文件发生变化，请重新运行')
    count=len(rows)
    selected=[x for x in [opts.outcome,opts.group,*opts.strata] if x is not None]
    if len(selected)!=len(set(selected)) or any(n not in keys for n in selected):
        raise ValueError('结局、分组和分层列需互不相同且存在于表头')
    if opts.row_key:
        if opts.row_key not in keys or opts.row_key in selected:raise ValueError('行号列须存在且不能兼作分析变量')
        i=keys.index(opts.row_key)
        profile['key_check']={'field':opts.row_key,'missing':sum(row[i] is None for row in rows),
            'duplicate_nonmissing':sum(n-1 for k,n in Counter(row[i] for row in rows).items() if k is not None),
            'duplicates_without_key':count-len({row[:i]+row[i+1:] for row in rows})}
    trace['checks']['data']={k:profile[k] for k in ('rows','column_count','missing_cells','duplicate_rows','sha256')}
    trace['steps'].append({'local_check':'read-entire-table','status':'done'})
    trace['review_hints']=['不自动排除重复观测。先查验观察单位、缺失编码和重复层级。',*profile['warnings']]
    questions=['每行是什么观察单位，哪个字段是结局，测量窗口和单位是什么？',
               '组别如何定义，比较方向是什么？同一对象是否多次测量，是否有配对、批次或聚类？',
               '哪些行应纳入？缺失码和排除规则如何确定？优先使用预先指定的分析方案。']
    if opts.outcome:
        questions=['每行代表哪个实验单位？确认 '+display(opts.outcome)+' 的定义、测量窗口和单位。',
            '分组如何分配？是否有同一对象多次测量、配对或批次结构？',
            '缺失码与排除规则如何定义，是否已有分析计划？']
        if opts.contrast:
            questions[1]='已按 '+display(opts.contrast[0])+' 减 '+display(opts.contrast[1])+' 比较。分组如何分配，是否有重复、配对或批次结构？'
    files={'profile.json' :db.dump(profile),'questions.md':'# 写作前需要核实\n\n'+'\n'.join('- '+x for x in questions)}
    if opts.outcome and not opts.event is None and not opts.event.strip():raise ValueError('事件值不能为空')
    if not opts.outcome:
        if opts.group or opts.event or opts.strata or opts.contrast or opts.word or opts.unit or opts.verify:
            raise ValueError('先指定 --outcome，或仅运行表格检查')
        trace['checks']['stage']='profile'
        db.write(folder,files)
        return
    if opts.strata and not opts.group:raise ValueError('使用 --strata 时需要 --group')
    if not 0<=opts.digits<=8:raise ValueError('展示精度须为 0 至 8')
    if opts.event is not None and opts.unit:raise ValueError('比例在结果中以百分数报告，请省略 --unit')
    if opts.contrast and (not opts.group or len(set(opts.contrast))<2):raise ValueError('对比需指定分组和两个不同水平')
    index={k:keys.index(k) for k in selected}
    miss=Counter();valid=[]
    for row in rows:
        absent=tuple(k for k,i in index.items() if row[i] is None)
        if absent:miss[absent]+=1
        else:valid.append(row)
    if not valid:raise ValueError('所选字段没有完整记录，请核实缺失编码')
    i=index[opts.outcome]
    if opts.event is not None:
        if not any(r[i]==opts.event for r in valid):raise ValueError('事件值在分析样本中未出现，请核实编码和比较方向')
    elif any(tablefile.numeric(r[i]) is None for r in valid):
        raise ValueError('结局含非数值，先查单位、缺失编码或显式指定 --event')
    if opts.contrast and not set(opts.contrast)<={r[index[opts.group]] for r in valid}:
        raise ValueError('对比水平必须在有效记录中均出现')
    def fmt(x):
        return format(x.quantize(Decimal(1).scaleb(-opts.digits),rounding=ROUND_HALF_UP),'f') if x is not None else '不可估'
    rate=opts.event is not None
    label=display(opts.outcome)+(' = '+display(opts.event) if rate else '')
    unit='%' if rate else display(opts.unit or '')
    result={'stage':'descriptive','source_sha256':profile['sha256'],'source_file':profile['filename'],
        'sheet':profile.get('sheet'),'rows':count,'included':len(valid),'excluded_incomplete':count-len(valid),
        'incomplete_patterns':[{'fields':list(k),'count':v} for k,v in miss.items()],
        'spec':{k:getattr(opts,k) for k in ('row_key','outcome','group','strata','event','contrast','unit','digits')},
        'metric':'proportion' if rate else 'mean','groups':[],'contrasts':[],'warnings':[],
        'formula':'100 × count(event) / n' if rate else 'sum / n，样本标准差分母为 n−1',
        'inference':'描述性结果，未检验独立性、组间显著性或因果关系。'}
    if miss:result['warnings'].append('各层及总计均用所选列完整的记录，请核实缺失原因。')
    if profile.get('key_check',{}).get('duplicate_nonmissing'):result['warnings'].append('行号有重复。请先核实观测层级。')
    duplicates=profile.get("key_check",{}).get("duplicates_without_key",profile["duplicate_rows"])
    if duplicates:
        desc=('除行号外字段相同' if opts.row_key else '字段相同')
        result['warnings'].append(f'有 {duplicates} 条{desc}的重复记录。未删除，请核实是否属于独立观测。')
    by=[opts.group] if opts.group else []
    axes=[[]]+([by] if by else [])+([opts.strata+by] if opts.strata else [])
    lines=[];summaries=[];contrasts=[]
    header=['编号','条件','有效行','事件数','比例 (%)'] if rate else ['编号','条件','有效行','均值','标准差','中位数']
    records=[]
    with localcontext() as ctx:
        ctx.prec=300
        for cols in axes:
            groups=defaultdict(list);paired=defaultdict(dict)
            for row in valid:
                bucket=tuple(row[index[c]] for c in cols)
                groups[bucket].append(row[i])
                if len(groups)>200:raise ValueError('分组超过 200，请检查是否把编号或连续变量用作类别')
            for vals,ys in sorted(groups.items()):
                n=len(ys);match=dict(zip(cols,vals))
                name='，'.join(display(c)+'='+display(v) for c,v in match.items()) or '总体'
                item={'id':f'G{len(result["groups"])+1:03}','where':match,'n':n}
                if rate:
                    hits=ys.count(opts.event);measure=Decimal(100)*hits/n
                    item.update(events=hits,denominator=n,percent=str(measure),display=fmt(measure))
                    detail=f'{hits}/{n}（{fmt(measure)}%）'
                else:
                    v=list(map(Decimal,ys));total=sum(v);measure=total/n
                    std=stats.stdev(v) if n>1 else None
                    item.update(sum=str(total),mean=str(measure),display=fmt(measure),median=str(stats.median(v)),
                        min=str(min(v)),max=str(max(v)),sd=str(std) if std is not None else None)
                    detail=f'均值 {fmt(measure)}{unit}，样本标准差 {fmt(std)}，中位数 {fmt(stats.median(v))}'
                records.append([item["id"],name,n,hits,fmt(measure)] if rate else
                               [item["id"],name,n,fmt(measure),fmt(std),fmt(stats.median(v))])
                result['groups'].append(item)
                lines.append(f'| {item["id"]} | {name} | {n} | {detail} |')
                if len(summaries)<9:summaries.append(name+('的比例为 '+detail if rate else '的'+detail))
                if cols and opts.contrast:paired[vals[:-1]][vals[-1]]=(item['id'],measure)
            for vals,pair in paired.items():
                stratum=dict(zip(cols[:-1],vals))
                name='，'.join(display(c)+'='+display(v) for c,v in stratum.items()) or '总体'
                x,y=opts.contrast
                if x not in pair or y not in pair:
                    result['warnings'].append(name+' 缺少一个比较水平，未计算差值。');continue
                delta=pair[x][1]-pair[y][1]
                u='个百分点' if rate else unit
                result['contrasts'].append({'where':stratum,'left':pair[x][0],'right':pair[y][0],
                    'delta':str(delta),'unit':u,'display':fmt(delta)})
                contrasts.append(f'{name}差值为 {fmt(delta)} {u}'.strip())
    summary=f'共 {count} 行，按所选变量完整性纳入 {len(valid)} 行。'
    method=summary+'以原始行作描述性汇总，保留重复值。'
    method+=('计算 '+label+' 的记录比例。' if rate else '对 '+label+' 计算均值、样本标准差和中位数。')
    if opts.group:method+='以 '+display(opts.group)+' 分组。'
    if opts.strata:method+='另按 '+'、'.join(map(display,opts.strata))+' 分层。'
    if duplicates:method+=result['warnings'][-1]
    if opts.contrast:method+='按 '+display(opts.contrast[0])+' 减 '+display(opts.contrast[1])+' 比较，使用未舍入的统计量计算差值。'
    text=summaries[0]+'。分组结果见下表。'
    question='所选结果变量在当前数据中如何分布？'
    if opts.group:question='以 '+display(opts.group)+' 分组，比较 '+label+(' 的比例' if rate else ' 的分布')+'。'
    if opts.model:
        result['inference']='本页仅汇报描述量。模型与适用条件见同目录 estimates.json 及上一级 trace.json，不据此作因果推断。'
        if opts.design=='exploratory':result['inference']+='模型假设各行独立，仅供探索。'
    fields=dict(title=label+' 的描述性分析',authors='仅凭数据生成的工作稿，署名待确认',
        abstract=summary+summaries[0]+'。'+result['inference'],keywords='描述性统计，'+display(opts.outcome),
        intro=question,methods=method,results=summaries[0]+'。'+'。'.join(contrasts[:4])+('。' if contrasts else '')+'分组结果见下表。', 
        discussion=result['inference']+' '+' '.join(questions),declarations='数据授权、伦理、资助及利益冲突由研究者核实。',
        references='数据来源为 '+display(opts.input.name)+'。外部参考文献待补。' )
    tab='# '+fields['title']+'\n\n## 方法中的可复算部分\n\n'+method+'\n\n## 结果\n\n'+text+'\n\n| 编号 | 条件 | 有效行数 | 描述统计 |\n|---|---|---:|---|\n'+'\n'.join(lines)
    if contrasts:tab+='\n\n## 分组差值\n\n'+'\n'.join('- '+s for s in contrasts)
    tab+='\n\n## 解释边界\n\n'+fields['discussion']+'\n\n'+'\n'.join('- '+x for x in result['warnings']+questions)
    files.update({'analysis.json':db.dump(result),'draft.md':tab,'fields.json':db.dump(fields)})
    import csv,io
    buf=io.StringIO(newline='')
    writer=csv.writer(buf)
    for row in [header]+records:
        writer.writerow([("'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) and tablefile.numeric(v) is None else v) for v in row])
    files['groups.csv']=buf.getvalue().encode('utf-8-sig')
    if rate and result['contrasts']:
        by_id={x['id']:x for x in result['groups']}
        facts={};marked=[]
        for i,pair in enumerate(result['contrasts'],1):
            key='C%03d'%i
            x,y=by_id[pair['left']],by_id[pair['right']]
            scope='，'.join(display(c)+'='+display(v) for c,v in pair['where'].items()) or '总体'
            facts[key]=dict(kind='rate',scope=scope,source=display(opts.input.name)+' '+x['id']+' 和 '+y['id'],
                limit='只描述当前分层的记录比例。',metric=label,digits=str(opts.digits),
                left_events=str(x['events']),left_n=str(x['n']),right_events=str(y['events']),right_n=str(y['n']))
            def token(f):return '{{'+key+'.'+f+'}}'
            marked.append(token('scope')+'中，'+token('metric')+' 在 '+display(opts.contrast[0])+' 组占 '+token('value')+
                          '，在 '+display(opts.contrast[1])+' 组占 '+token('baseline')+'，前者相对后者'+token('change')+'。')
        files['rates.json']=db.dump(facts)
        files['rate-claims.md']='\n\n'.join(marked)
    db.write(folder,files)
    trace['checks'].update(stage='descriptive',included=len(valid),groups=len(lines),contrasts=len(contrasts))
    trace['review_hints']+=result['warnings']
    trace['steps'].append({'local_check':'summarize-observations','status':'done'})
    if opts.word or opts.verify:
        template.run(root/'assets/templates/article-zh.docx',fields,folder/'working-draft.docx')
        put_table(folder/'working-draft.docx',header,records)
        if opts.verify:
            reviewed=verify_table(folder/'working-draft.docx',opts.verify)
            trace['checks']['verify_data']=reviewed
            if not reviewed['matched']:trace['warnings'].append('Word 表格、分组、差值或原始量纲与重新计算的工作稿不同，请核对具体位置。')
            trace['steps'].append({'local_check':'compare-signed-values','status':'done' if reviewed['matched'] else 'needs-review'})
        trace['steps'].append({'local_check':'descriptive-work-draft' ,'status':'done'})

    if advanced:
        try:
            import models
            models.execute(opts,result,valid,index,folder,trace)
        except ImportError as e:
            raise ValueError('缺少分析或制图依赖，请在隔离环境安装 scripts/requirements-analysis.txt。'+str(e)) from e

def put_table(path,header,records):
    """Insert a native Word table in the bundled Chinese working template only."""
    import zipfile,io
    from xml.sax.saxutils import escape
    widths=[900,3560,1000,1600,1200,1100] if len(header)==6 else [900,4050,1300,1300,1810]
    edges=''.join(f'<w:{edge} w:val="single" w:sz="4" w:color="CEDBDE"/>' for edge in ['top','bottom','insideH'])
    parts=['<w:tbl><w:tblPr><w:tblW w:type="dxa" w:w="9360"/><w:tblBorders>'+edges+'</w:tblBorders><w:tblLayout w:type="fixed"/></w:tblPr><w:tblGrid>',
           ''.join(f'<w:gridCol w:w="{w}"/>' for w in widths),'</w:tblGrid>']
    for j,row in enumerate([header]+records):
        parts.append('<w:tr><w:trPr><w:cantSplit/>'+('<w:tblHeader/>' if j==0 else '')+'</w:trPr>')
        for i,(v,w) in enumerate(zip(row,widths)):
            align='right' if i>=2 else 'left'
            color='E6EFF1' if j==0 else 'F5F8F8' if j%2==0 else 'FFFFFF'
            value=escape(display(v))
            parts.append(f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/><w:shd w:fill="{color}"/></w:tcPr>'
                f'<w:p><w:pPr><w:spacing w:before="44" w:after="44" w:line="260" w:lineRule="auto"/><w:jc w:val="{align}"/></w:pPr>'
                '<w:r><w:rPr>'+('<w:b/>' if not j else '')+f'<w:sz w:val="20"/></w:rPr><w:t>{value}</w:t></w:r></w:p></w:tc>')
        parts.append('</w:tr>')
    parts.append('</w:tbl>')
    result=io.BytesIO()
    with zipfile.ZipFile(path) as src,zipfile.ZipFile(result,'w') as out:
        for item in src.infolist():
            data=src.read(item)
            if item.filename=='word/document.xml':
                xml=data.decode('utf8')
                marker=xml.index('</w:p>',xml.index('w:name="rw_results"'))+6
                data=(xml[:marker]+''.join(parts)+xml[marker:]).encode('utf8')
            out.writestr(item,data)
    path.write_bytes(result.getvalue())


def verify_table(expected,candidate):
    """Check the generated table and signed numeric sequence, including derived contrasts."""
    import zipfile,quality,materials
    def view(path):
        if path.suffix.lower()!='.docx':raise ValueError('--verify 需要 Word 工作稿副本')
        with zipfile.ZipFile(path) as z:
            if z.getinfo('word/document.xml').file_size>16<<20:raise ValueError('正文超过 16 MiB')
            xml=materials.safe_xml(z.read('word/document.xml'))
        def text(node):return ''.join(t.text or '' for t in node.iter('t')).replace('−','-')
        grid=[[text(tc) for tc in tr.findall('tc')] for tr in xml.iter('tr')]
        signed=[[a.value,a.unit] for para in xml.iter('p') for a in quality.anchors(text(para))]
        return grid,signed
    before,nums=view(expected)
    after,got=view(candidate)
    rows=[i for i in range(max(len(before),len(after))) if before[i:i+1]!=after[i:i+1]]
    positions=[i+1 for i in range(max(len(nums),len(got))) if nums[i:i+1]!=got[i:i+1]]
    return {'matched':not rows and not positions,'changed_table_rows':rows[:100],
            'numeric_positions':positions[:100],'scope':'表头为第 0 行，数据行从 1 计。按顺序核对表格和所有段落的带符号数值与单位，改序也需复核。'}
