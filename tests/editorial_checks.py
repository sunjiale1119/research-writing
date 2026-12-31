"""Check routing on short tasks and prove an edit cannot silently alter evidence."""
import json
from pathlib import Path
import sys

ROOT = Path(sys.argv[1] if len(sys.argv)>1 else Path(__file__).parents[1]).resolve()
sys.path.insert(0,str(ROOT/'scripts'))
import quality
import router

REG=json.loads((ROOT/'registry.yaml').read_text(encoding='utf8'))


def local(prompt, sid, scope, mode, readonly=False):
    result=router.suggest(REG,prompt)
    assert [s['id'] for s in result['steps']]==[sid],(prompt,result['steps'])
    assert result['steps'][0]['editorial_mode']==mode,prompt
    assert not result['figure_policy']['required'] and 'topic_plan' not in result,prompt
    c=result['constraints']
    assert c['read_only']==readonly and c['scope']==[scope] and c['protect_body'],(prompt,c)
    if readonly or scope in ('paragraph','figures'):
        assert not c['editable_fields'],c
    return result


def examples():
    for prompt in ('把下面的零散笔记整理成一段中文论文正文','请把几条要点写成一段综述，正文不动',
                   '只把阅读笔记写成学术段落','把下面的要点写成一段中文学术论文，用于引言'):
        local(prompt,'22','paragraph','paragraph')
    for prompt in ('这段中文综述有点翻译腔，先帮我看看','这段有点AI味，先不改稿',
                   '只分析这段综述是否在逐篇罗列，不要改原文'):
        local(prompt,'22','paragraph','diagnose',True)
    wait=local('这段话有点翻译腔，等我确认后再润色','22','paragraph','diagnose',True)
    assert wait['constraints']['wait_for_confirmation']
    local('仅润色这段中文综述，保留作者原意','22','paragraph','polish')
    local('只润色这段英文 LaTeX，保留原有公式、引文和结论','24','paragraph','polish')
    local('用这组数据写一段消融实验分析','05','paragraph','results')
    local('请把表里的实验结果写成一段用于论文的分析','01','paragraph','results')
    local('只去掉摘要里的翻译腔，正文不动','22','abstract','polish')
    for prompt in ('给表 2 写个英文标题','请按原稿给图1、表2写一个英文标题',
                   '只改图题和表题，保留论文标题','给图3拟一个标题，只要标题不要图注',
                   '英文表题润色，不改正文','Write a title for Table 2'):
        local(prompt,'20','figures','caption')
    local('只检查表题，不改正文','20','figures','diagnose',True)
    local('将中文图题翻译成英文','25','figures','translate')
    assert router.suggest(REG,'只改论文标题，不要动图标题和表标题')['constraints']['editable_fields']==['title']
    assert router.suggest(REG,'根据这段笔记写一篇完整中文论文')['figure_policy']['required']


def risks(before,after):
    return {i['code'] for i in quality.compare({'abstract':before},{'abstract':after})}


def markup():
    text=r'原研究给出 $x_i-y_i$，对应 \eqref{eq:err} 和 \textcite[3]{smith}。'
    assert not risks(text,text.replace('原研究给出','研究报告了'))
    for formula in [r'$x_i-y_i$',r'\(x-y\)',r'\[x-y\]',r'$$x-y$$',r'\begin{equation}x-y\end{equation}']:
        assert 'formula' in risks(formula,formula.replace('-','+')),formula
    assert 'formula' not in risks('The costs were $5 and $10.', 'Costs ranged from $5 to $10.')
    assert 'cross_reference' in risks(text,text.replace('eq:err','eq:other'))
    assert 'citations' in risks(text,text.replace('smith','jones'))
    assert 'significance' in risks('正确率提高。','正确率显著提高。')
    assert 'lost_qualification' in risks('这可能与排序有关。','这与排序有关。')


if __name__=='__main__':
    examples()
    markup()
    print('passed local drafting, minimal editing, protected fields, figures, citations and math checks')
