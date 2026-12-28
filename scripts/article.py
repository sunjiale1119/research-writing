"""Assemble an evidence-bound Chinese manuscript from human/host-written narrative and live results."""
import hashlib, re, io, zipfile
from docx import Document
from docx.shared import Mm, Pt, RGBColor
from docx.enum.text import WD_TAB_ALIGNMENT, WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from models import write_json,tokens
INK='193247'; BODY='243A48'; MUTE='4A6171'; ACC='006965'
def el(tag,**attrs):
    t=OxmlElement('w:'+tag)
    for k,v in attrs.items():t.set(qn('w:'+k),str(v))
    return t

def run(p,text,size=10.8,bold=False,color=BODY,font='宋体'):
    r=p.add_run(str(text))
    r.font.name='Arial' if bold else 'Calibri'
    r.font.size=Pt(size)
    r.font.bold=bold
    r.font.color.rgb=RGBColor.from_string(color)
    r._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'微软雅黑' if bold else font)
    return r

def fmt(p,leading=18,before=0,after=5):
    t=p.paragraph_format
    t.space_before=Pt(before);t.space_after=Pt(after);t.line_spacing=Pt(leading)
    t.widow_control=True
    return p

def prepare(a,report,drawings,spec):
    if spec.get('analysis_id')!=report['analysis_id']:raise ValueError('稿件与本轮数据或分析参数不匹配，请回到 estimates.json 重核文稿')
    if len(drawings)!=2:raise ValueError('图文模式需用 --contrast 指定两组比较方向')
    keys=['title','running','subtitle','abstract','keywords','introduction','methods','result1','result2',
          'discussion','limitations','conclusion','declarations','table1','table2','references']
    values=tokens(a,report)
    used={}
    def bind(t):
        if not isinstance(t,str) or not t.strip():raise ValueError('文章字段和表格单元需为非空文本')
        def sub(m):
            name=m[1]
            if name not in values:raise ValueError('未知数值引用 '+name)
            used[name]=values[name]
            return used[name]
        text=re.sub(r'\{\{([A-Za-z0-9_.]+)\}\}',sub,t)
        if '{{' in text or '}}' in text:raise ValueError('文稿中有未解析占位符')
        return text
    out={}
    for k in keys:
        if k not in spec:raise ValueError('文章缺少 '+k)
        d=spec[k]
        if k.startswith('table'):
            cols=d['columns'];weights=d['widths'];rows=d['rows']
            if not (2<=len(cols)<=8 and len(cols)==len(weights) and all(isinstance(x,(float,int)) and 0<x<=100 for x in weights)
                    and rows and all(len(x)==len(cols) for x in rows)):
                raise ValueError('表头、宽度及每行长度必须对应')
            out[k]={'title':bind(d['title']),'note':bind(d['note']),'widths':weights,
                    'data':[[bind(x) for x in row] for row in [cols]+rows]}
        elif k=='references':
            if not isinstance(d,list) or not d:raise ValueError('请提供已查验的题录列表')
            out[k]=[bind(x) for x in d]
        else:out[k]=bind(d)
    if not used:raise ValueError('图文稿需要绑定分析结果')
    citations={int(x) for k,t in out.items() if isinstance(t,str) for x in re.findall(r'\[(\d+)\]',t)}
    if citations!=set(range(1,len(out['references'])+1)):raise ValueError('正文引用 [n] 与题录不一一对应')
    return out,used

def assemble(folder,report,drawings,a,spec,trace,brief=False):
    if brief:data,used=spec,tokens(a,report)
    else:data,used=prepare(a,report,drawings,spec)
    doc=Document()
    doc.core_properties.author=''
    doc.core_properties.title=data['title']
    doc.core_properties.subject='科研写作工作稿'
    sec=doc.sections[0];sec.page_width=Mm(210);sec.page_height=Mm(297)
    sec.left_margin=sec.right_margin=Mm(23)
    sec.top_margin=Mm(22);sec.bottom_margin=Mm(21)
    sec.header_distance=Mm(11);sec.footer_distance=Mm(11)
    style=doc.styles['Normal']
    style.font.name='Calibri';style.font.size=Pt(10.8)
    style._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'宋体')
    for head,where in [(True,sec.header),(False,sec.footer)]:
        p=fmt(where.paragraphs[0],15,0,0)
        p.style=doc.styles['Normal']
        p.paragraph_format.tab_stops.add_tab_stop(Mm(163),WD_TAB_ALIGNMENT.RIGHT)
        run(p,data['running'] if head else '研究工作稿    /    研究设计与声明待核实',9,head,ACC if head else MUTE,'微软雅黑')
        if head:run(p,'\t'+a['source_file'],9,False,MUTE)
        else:
            run(p,'\t',9)
            p._p.append(el('fldSimple',instr='PAGE'))
        edge=el('pBdr')
        edge.append(el('bottom' if head else 'top',val='single',sz='6' if head else '4',space='4',color='9FBFBD' if head else 'CEDCDE'))
        p._p.get_or_add_pPr().append(edge)
    def heading(label,page=False):
        p=fmt(doc.add_paragraph(style='Heading 1'),23,0 if page else 6,5)
        p.paragraph_format.page_break_before=page
        run(p,label,13.6,True,ACC)
    def para(value,small=False):
        for line in value.splitlines():
            if not line.strip():continue
            p=fmt(doc.add_paragraph(),15.6 if small else 20.4,0,6)
            run(p,line,10 if small else 11.5,False,MUTE if small else BODY)
    def cap(title):
        p=fmt(doc.add_paragraph(),17,6,4)
        p.paragraph_format.keep_with_next=True
        run(p,title,10.5,True,INK)
    def grid(num):
        tb=data['table'+str(num)]
        cap('表 '+str(num)+'　'+tb['title'])
        widths=[Mm(163*w/sum(tb['widths'])) for w in tb['widths']]
        t=doc.add_table(rows=0,cols=len(widths))
        t.autofit=False;t.alignment=WD_TABLE_ALIGNMENT.CENTER
        for col,w in zip(t.columns,widths):col.width=w
        edges=el('tblBorders')
        for k in ('top','bottom','insideH'):edges.append(el(k,val='single',sz='7' if k!='insideH' else '3',color='7FA9A7' if k!='insideH' else 'D7E4E4'))
        t._tbl.tblPr.append(edges)
        for i,v in enumerate(tb['data']):
            row=t.add_row();tr=row._tr.get_or_add_trPr()
            tr.append(el('cantSplit'))
            if i==0:tr.append(el('tblHeader'))
            for j,(value,c,w) in enumerate(zip(v,row.cells,widths)):
                c.width=w;c.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
                c._tc.get_or_add_tcPr().append(el('shd',fill='E4F1EF' if i==0 else 'F5F8F9' if i%2==0 else 'FFFFFF'))
                p=fmt(c.paragraphs[0],14.5,3.5,3.5)
                p.alignment=WD_ALIGN_PARAGRAPH.RIGHT if j else WD_ALIGN_PARAGRAPH.LEFT
                run(p,value,9.5,not i,INK,'微软雅黑')
        p=fmt(doc.add_paragraph(),14,4,5)
        run(p,'注　'+tb['note'],9,False,MUTE)
    def fig(index):
        item=drawings[index-1]
        img=item['files']['png']
        raw=(folder/img['file']).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=img['sha256']:raise ValueError('图像文件发生变化')
        p=doc.add_paragraph()
        p.paragraph_format.keep_with_next=True;p.alignment=WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.line_spacing=1.0;p.paragraph_format.space_after=Pt(0);p.paragraph_format.space_before=Pt(8)
        picture=p.add_run().add_picture(io.BytesIO(raw),width=Mm(157))
        picture._inline.docPr.set('descr',item['alt'])
        cap('图 '+str(index)+'　'+item['title'])
        para(item['caption'],True)
    if not brief:
        run(fmt(doc.add_paragraph(),29,2,4),data['title'],19,True,INK)
        run(fmt(doc.add_paragraph(),18,0,9),data['subtitle'],11,False,ACC,'微软雅黑')
        p=fmt(doc.add_paragraph(),19,0,7)
        run(p,'摘要　',10.6,True,ACC);run(p,data['abstract'],11.1)
        p=fmt(doc.add_paragraph(),16,0,7)
        run(p,'关键词　',10,True,ACC);run(p,data['keywords'],10)
        heading('1　引言');para(data['introduction'])
        heading('2　数据与方法');para(data['methods'])
    heading('1　'+data['title'] if brief else '3　结果',not brief);para(data['result1']);grid(1);fig(1)
    heading(('2　' if brief else '3　结果（续）　')+('模型与敏感性分析' if report['analysis'] else '分组差值'),True)
    para(data['result2']);grid(2);fig(2)
    if report['config']['design']=='exploratory':
        para('推断边界　'+report['cautions'][0],True)
    if not brief:
        heading('4　讨论',True);para(data['discussion'])
        para(data['limitations'])
        heading('5　结论');para(data['conclusion'])
        heading('数据可用性与研究声明');para(data['declarations'],True)
        heading('参考文献')
        for i,line in enumerate(data['references'],1):
            p=fmt(doc.add_paragraph(),15.3,0,4)
            p.paragraph_format.left_indent=Mm(7);p.paragraph_format.first_line_indent=Mm(-7)
            run(p,'['+str(i)+']  ',9.4,True,ACC);run(p,line,10.0,False,BODY)
    output=folder/('illustrated-results.docx' if brief else 'paper.docx')
    doc.save(output)
    verify=Document(output)
    for i,t in enumerate(verify.tables,1):
        if [[c.text for c in row.cells] for row in t.rows]!=data['table'+str(i)]['data']:raise ValueError('表格回读不一致')
    with zipfile.ZipFile(output) as z:
        hashes={hashlib.sha256(z.read(f)).hexdigest() for f in z.namelist() if f.startswith('word/media/')}
        if hashes!={d['files']['png']['sha256'] for d in drawings}:raise ValueError('Word 配图与底图不匹配')
    if len(verify.tables)!=2 or len(verify.inline_shapes)!=2:raise ValueError('插图或表格数量不符')
    if brief:
        write_json(folder/'illustrated-results.json',data)
        trace['checks'].update(stage='illustrated-results',tables=2,figures=2)
        trace['steps'].append({'local_check':'automatic-illustrated-results','status':'done'})
        return
    write_json(folder/'paper-fields.json',data)
    write_json(folder/'bindings.json',{'analysis_id':report['analysis_id'],'used':used,'all_values':tokens(a,report),
            'scope':'仅校验引用标识、插图、表格及绑定值，非绑定文字和研究解释仍需对照来源。'})
    trace['checks'].update(stage='illustrated-draft',tables=2,figures=2,bindings=len(used),
                           references=len(data['references']),paper_sha256=hashlib.sha256(output.read_bytes()).hexdigest())
    trace['steps'].append({'local_check':'bind-manuscript-and-read-back','status':'done'})
    trace['warnings'].append('工作稿。需核实设计、手写论断、题录与研究声明，并检查实际渲染。')


def results_only(folder,report,drawings,a,trace):
    """Automatic two-page data-only output. Keep unknown designs and level meanings explicit."""
    vals=tokens(a,report)
    cfg=report['config'];spec=cfg['spec'];names=cfg['names'];allrows=report['rows']
    rate=spec['event'] is not None
    series=allrows if rate else allrows[1:] or allrows
    labels=list(names['groups'].values())
    s=' − '.join(labels)
    m=report['analysis']
    unit='个百分点' if rate else names['unit']
    first=[[names['x'] if names['order'] else '范围',labels[0],labels[1],'差值'+('（'+unit+'）' if unit else '')]]
    second=[[first[0][0],'差值','95% 区间']]
    if not m:second[0]=[first[0][0],'差值','一组行数','另一组行数']
    elif not rate:second[0].extend(['原始 p','Holm p'])
    for r in series:
        def cell(c):
            return ((str(c['events'])+'/'+str(c['n'])+'  ('+c['display']+'%)') if rate else
                c['display']+' ± '+(format(c['sd'],'.2f') if c['sd'] is not None else '不可估'))
        first.append([r['name'],*map(cell,r['cells']),r['display']])
        line=[r['name'],r['display']]
        if m:
            line.append('[%.2f, %.2f]'%tuple(r['ci']))
            if not rate:line.extend([format(r['p'],'.3g'),format(r['holm_p'],'.3g')])
        else:line.extend(str(c['n']) for c in r['cells'])
        second.append(line)
    p1='数据文件 '+a['source_file']+' 共 '+str(a['rows'])+' 行。按所选变量的完整性纳入 '+str(a['included'])+' 行，排除 '+str(a['excluded_incomplete'])+' 行。'
    p1+='以 '+spec['group']+' 分组，'+('按 '+spec['strata'][0]+' 分层，' if spec['strata'] else '')+'比较 '+names['y']+'。按 '+s+' 计算差值。'
    p1+='\n'+'　'.join(a['warnings'])
    p1+='\n'+'、'.join(r['name']+' '+r['display']+unit for r in series)+'。结果仅对应本表，列代码的实际含义和独立单位需核实。'
    if not m:
        p2='本轮限于描述统计。没有根据类别或重复数推定独立性，也没有计算置信区间。'
        note='分母仅对应分析变量齐全的记录。'
    elif rate:
        p2='以 '+labels[1]+' 为参照组，'+('纳入 '+names['x']+' 的分类主效应后，' if names['order'] else '')+'二项逻辑回归的优势比为 '+vals['M.odds_ratio']+'（95% Wald 区间 '+vals['M.or_lo']+' 至 '+vals['M.or_hi']+'）。'
        if names['order']:
            p2+='加入组别和分层的交互项后，似然比检验 χ²('+vals['M.df_interaction']+') = '+vals['M.lr']+'，p = '+vals['M.p_interaction']+'。'
        note='差值按原始分子分母计算，单位为百分点。置信区间采用 Newcombe 方法。'
    else:
        p2='以组别与分层为分类因素，比较加性模型和含交互项的模型。交互检验 F('+vals['M.df_interaction']+', '+vals['M.df_resid']+') = '+vals['M.f']+'，p = '+vals['M.p_interaction']+'，偏 η² = '+vals['M.partial_eta2']+'。采用 HC3 重新估计协方差后，F = '+vals['M.hc3_f']+'，p = '+vals['M.hc3_p']+'。'
        note='层内比较使用双侧 Welch 检验，区间未校正。Holm 校正覆盖表中全部层。'
    if m:p2+='\n'+' '.join(report['cautions'][1 if cfg['design']=='exploratory' else 0:])
    data=dict(title=names['y']+'的分组比较',running='数据分析　 /　 仅据所选字段',result1=p1,result2=p2,
              table1=dict(title=names['y']+'的描述统计',note=('括号内为事件百分比。' if rate else '显示均值 ± 样本标准差。')+'分层次序按配置或代码顺序排列。',data=first,widths=[17,30,30,23]),
              table2=dict(title='两组差值与区间估计' if m else '两组差值与分母',note=note,data=second,
                          widths={3:[27,28,45],4:[25]*4,5:[17,16,31,17,19]}[len(second[0])]))
    assemble(folder,report,drawings,a,data,trace,brief=True)
