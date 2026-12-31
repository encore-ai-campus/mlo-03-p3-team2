"""Gold 드라이버에서 오프라인 CPU 추론 프로세스를 재사용합니다."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import perf_counter

MODEL_NAME = "aetin/kcELECTRA-interview-sentiment-3class"
MODEL_REVISION = "30cc7a0eea98b65690e7e03a8d09b97fe46cc640"
WEIGHTS_SHA256 = "ea00015564ee6e53c80eafc077ed548d4a8142e5b861e284917d7823bcae4de6"
LABELS = ("positive", "neutral", "negative")
ARCHIVE_ALIAS = "enshora-kcelectra"


class InferenceTimeout(RuntimeError):
    """추론 프로세스가 정해진 시간 안에 응답하지 않았습니다."""


def exchange(process: subprocess.Popen[str], payload: str) -> str:
    request, response = process.stdin, process.stdout
    assert request is not None and response is not None
    request.write(payload)
    request.flush()
    return response.readline()


class KcElectra:
    def __init__(
        self,
        batch_size: int,
        artifact: Path = Path(ARCHIVE_ALIAS),
        *,
        startup_timeout: float = 120,
        response_timeout: float = 60,
    ) -> None:
        self.batch_size = batch_size
        self.artifact = artifact
        self.startup_timeout = startup_timeout
        self.response_timeout = response_timeout
        self.process: subprocess.Popen[str] | None = None

    def close(self) -> None:
        process, self.process = self.process, None
        if process is None:
            return
        try:
            if process.stdin is not None:
                process.stdin.close()
            process.wait(timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            process.kill()
            process.wait()
        finally:
            if process.stdout is not None:
                process.stdout.close()

    def classify(self, messages: list[tuple[int, str]]) -> list[str]:
        timeout = self.response_timeout
        if self.process is None:
            timeout = self.startup_timeout
            artifact = self.artifact.resolve(strict=True)
            python = "Scripts/python.exe" if os.name == "nt" else "bin/python"
            env = os.environ.copy()
            env.update(
                PYTHONPATH=str(Path(__file__).parent),
                HF_HUB_OFFLINE="1",
                TRANSFORMERS_OFFLINE="1",
                TOKENIZERS_PARALLELISM="false",
                OMP_NUM_THREADS="1",
                MKL_NUM_THREADS="1",
            )
            self.process = subprocess.Popen(
                [
                    str(artifact / "runtime" / python),
                    "-u",
                    "-m",
                    "kc_electra",
                    str(artifact / "model"),
                ],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                encoding="utf-8",
                env=env,
            )

        try:
            with ThreadPoolExecutor(max_workers=1) as io:
                reply = io.submit(exchange, self.process, json.dumps(messages) + "\n")
                try:
                    line = reply.result(timeout=timeout)
                except TimeoutError as exc:
                    self.process.kill()
                    raise InferenceTimeout(
                        f"KcELECTRA {len(messages)}건 추론 요청 시간 초과 ({timeout:g}초)"
                    ) from exc
            if not line:
                raise RuntimeError("KcELECTRA 추론 프로세스가 응답 없이 종료됐습니다.")
            predictions = json.loads(line)
            ids = [message_id for message_id, _ in messages]
            if [item[0] for item in predictions] != ids:
                raise ValueError("메시지 ID 또는 결과 건수 불일치")
            labels = [item[1] for item in predictions]
            if any(label not in LABELS for label in labels):
                raise ValueError("지원하지 않는 감성 라벨")
            return labels
        except (OSError, ValueError, IndexError, KeyError, TypeError) as exc:
            raise RuntimeError("KcELECTRA 추론 응답이 유효하지 않습니다.") from exc
        except InferenceTimeout:
            self.close()
            raise


def run_worker(model_path: Path) -> None:
    started = perf_counter()
    weights = model_path / "model.safetensors"
    with weights.open("rb") as stream:
        checksum = hashlib.sha256()
        for data in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(data)
    if checksum.hexdigest() != WEIGHTS_SHA256:
        raise RuntimeError(
            "KcELECTRA 가중치 SHA-256이 고정 리비전과 일치하지 않습니다."
        )

    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    tokenizer = AutoTokenizer.from_pretrained(model_path, local_files_only=True)
    model = AutoModelForSequenceClassification.from_pretrained(
        model_path, local_files_only=True, use_safetensors=True
    ).eval()
    label_map = {index: label.lower() for index, label in model.config.id2label.items()}
    if len(label_map) != len(LABELS) or set(label_map.values()) != set(LABELS):
        raise RuntimeError("KcELECTRA 체크포인트의 라벨 구성이 예상과 다릅니다.")
    print(
        f"KcELECTRA model_load_seconds={perf_counter() - started:.3f}", file=sys.stderr
    )

    count = 0
    inference_seconds = 0.0
    try:
        for line in sys.stdin:
            messages = json.loads(line)
            started = perf_counter()
            encoded = tokenizer(
                [message[1] for message in messages],
                return_tensors="pt",
                padding=True,
                truncation=True,
                max_length=128,
            )
            with torch.inference_mode():
                indices = model(**encoded).logits.argmax(dim=-1).tolist()
            inference_seconds += perf_counter() - started
            predictions = [
                (message[0], label_map[index])
                for message, index in zip(messages, indices, strict=True)
            ]
            count += len(predictions)
            print(json.dumps(predictions), flush=True)
    finally:
        memory = ""
        if sys.platform == "linux":
            import resource

            rss_mib = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
            memory = f" peak_rss_mib={rss_mib:.1f}"
        print(
            f"KcELECTRA classified={count} inference_seconds={inference_seconds:.3f}{memory}",
            file=sys.stderr,
        )


if __name__ == "__main__":
    run_worker(Path(sys.argv[1]))
