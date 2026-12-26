"""평가 실행: python scripts/eval.py [--min-score 0.82]"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config, evaluate  # noqa: E402

parser = argparse.ArgumentParser()
parser.add_argument("--min-score", type=float, default=config.MIN_SCORE)
config.MIN_SCORE = parser.parse_args().min_score

cases = evaluate.load_cases()
report = evaluate.score(cases, evaluate.search_sources)
print(f"질문 {len(cases)}개, 유사도 기준 {config.MIN_SCORE}")
print(f"  정답 문서가 1위        {report['top1']:.0%}")
print(f"  정답 문서가 결과에 포함 {report['found']:.0%}")
print(f"  답이 없을 때 빈 결과    {report['refused']:.0%}")
print(f"  권한 누출              {len(evaluate.leaks(cases))}건")
for failure in report["failures"]:
    print(f"  실패: [{failure['user']}] {failure['question']} → {failure['got'] or '없음'}")
