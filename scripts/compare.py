"""LangGraph 흐름 전체를 모델·재검색 설정별로 평가해 docs/eval-results.md에 기록한다.

python scripts/compare.py [모델 ...]   (ollama serve 필요)
"""
import sys
import tempfile
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config, evaluate, llm  # noqa: E402

models = sys.argv[1:] or ["qwen2.5:14b", "gemma3:12b"]
# 평가 기록이 실제 사용 기록에 섞이지 않게 한다.
config.TRACE_PATH = Path(tempfile.mkdtemp()) / "traces.jsonl"

cases = evaluate.load_cases()
sets = {"새 질문": "holdout", "기준값 조정에 쓴 질문": "tune"}
rows, failures = [], []
for model in models:
    config.LLM_PROVIDER, config.LLM_MODEL = "ollama", model
    llm.chat("", "안녕")  # 모델 로딩 시간은 측정에서 뺀다.
    for rewrite in (True, False):
        config.REWRITE_ENABLED = rewrite
        label = f"{model} / 재검색 {'켬' if rewrite else '끔'}"
        results = {}

        def ask(case):
            results[case["question"], case["user"]] = result = evaluate.ask_agent(case)
            return result

        for name, key in sets.items():
            subset = [c for c in cases if c["set"] == key]
            report = evaluate.score_answers(subset, ask)
            rows.append(
                f"| {name} ({len(subset)}) | {label} | {report['correct']:.0%} "
                f"| {report['refused']:.0%} | {report['seconds']:.2f}초 |"
            )
            if key == "holdout":
                failures.append((label, report["failures"]))
            print(rows[-1], flush=True)

lines = [
    "# 평가 결과",
    "",
    f"{date.today()} 측정. `python scripts/compare.py`로 다시 만듭니다. 유사도 기준 {config.MIN_SCORE}.",
    "",
    "- 정답률: 답이 있는 질문의 답변에 정답 표현이 들어간 비율",
    "- 거절률: 답이 없거나 권한이 없는 질문에 '자료를 찾을 수 없습니다'로 답한 비율",
    "- 시간: 질문당 평균 처리 시간(모델 로딩 제외, 측정한 컴퓨터에 따라 다름)",
    "",
    "| 질문 세트 | 설정 | 정답률 | 거절률 | 시간 |",
    "|---|---|---|---|---|",
    *sorted(rows, key=lambda r: not r.startswith("| 새 질문")),
    "",
    "## 새 질문에서 틀린 것",
]
for label, failed in failures:
    lines += ["", f"### {label}", ""]
    lines += [
        f"- [{f['user']}] {f['question']} → {' '.join(f['got'].split())[:80]}" for f in failed
    ] or ["- 없음"]
output = config.BASE_DIR / "docs" / "eval-results.md"
output.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"저장: {output}")
