"""Regression checks for the academic-language gate."""
from __future__ import annotations
import json
import sys
from pathlib import Path
ROOT=Path(sys.argv[1] if len(sys.argv)>1 else Path(__file__).parents[1]).resolve()
def main():
    style=(ROOT/'references'/'academic-style.md').read_text(encoding='utf-8')
    skill=(ROOT/'SKILL.md').read_text(encoding='utf-8')
    review=(ROOT/'workflows'/'review-paper.md').read_text(encoding='utf-8')
    route=(ROOT/'shared'/'routing.md').read_text(encoding='utf-8')
    for text, markers, label in [
        (style, ('术语稳定','主张有边界','连接有依据','文体一致','style-review.md','needs-revision'), 'style reference'),
        (skill, ('学术表达硬约束','academic-writing-skills-zh-cn','学术表达与文体验收'), 'controller gate'),
        (review, ('学术表达门槛','02','22','style-review.md'), 'review routing'),
        (route, ('中文完整稿','强制读取 22'), 'routing'),
    ]:
        missing=[m for m in markers if m not in text]
        assert not missing, f'{label}: {missing}'
    print(json.dumps({'passed':4,'checks':['academic register','claim boundaries','mandatory Chinese style pass','style review artifact']},ensure_ascii=False,indent=2))
if __name__=='__main__': main()
