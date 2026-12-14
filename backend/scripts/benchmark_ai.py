"""Benchmark Qwen3-VL GGUF on local RTX 4050 6GB VRAM via llama-server."""
import base64
import io
import json
import statistics
import subprocess
import sys
import time
from pathlib import Path
import httpx
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
LLAMA_SERVER = ROOT / "runtime" / "llama.cpp" / "llama-server.exe"


def query_gpu_mem() -> tuple[int, int, int]:
    out = subprocess.check_output(
        [
            "nvidia-smi",
            "--query-gpu=memory.total,memory.used,memory.free",
            "--format=csv,noheader,nounits",
        ],
        text=True,
    ).strip()
    total, used, free = [int(x.strip()) for x in out.split(",")]
    return total, used, free


def make_test_image_b64() -> str:
    img = Image.new("RGB", (512, 512), (240, 245, 250))
    draw = ImageDraw.Draw(img)
    # Draw a simple black backpack silhouette for vision test
    draw.rounded_rectangle([140, 120, 372, 420], radius=40, fill=(30, 35, 45))
    draw.rounded_rectangle([185, 240, 327, 360], radius=16, fill=(55, 62, 75))
    draw.arc([195, 70, 317, 160], start=180, end=360, fill=(30, 35, 45), width=18)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def run_benchmark(model_path: Path, mmproj_path: Path, port: int = 8081):
    print(f"=== Benchmarking {model_path.name} ===")
    cmd = [
        str(LLAMA_SERVER),
        "-m", str(model_path),
        "--mmproj", str(mmproj_path),
        "--host", "127.0.0.1",
        "--port", str(port),
        "-c", "4096",
        "-ngl", "99",
        "--parallel", "1",
        "--flash-attn", "on",
    ]
    t_start = time.perf_counter()
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    base_url = f"http://127.0.0.1:{port}"
    try:
        # Wait for health
        ready = False
        for _ in range(90):
            if proc.poll() is not None:
                out = proc.stdout.read() if proc.stdout else ""
                print("SERVER EXITED EARLY:\n", out[-1500:])
                return {"ok": False, "error": "server_exited"}
            try:
                r = httpx.get(f"{base_url}/health", timeout=2.0)
                if r.status_code == 200:
                    ready = True
                    break
            except Exception:
                pass
            time.sleep(0.5)
        if not ready:
            return {"ok": False, "error": "startup_timeout"}

        cold_start_s = round(time.perf_counter() - t_start, 2)
        total_vram, used_vram, free_vram = query_gpu_mem()
        print(f"Cold start: {cold_start_s}s | VRAM: {used_vram}/{total_vram} MiB (free: {free_vram} MiB)")

        sys_prompt = (
            'Phân tích tìm kiếm thương mại điện tử tiếng Việt. Chỉ trả JSON: '
            '{"normalized_query":"...","category_slug":null,"attributes":{},"min_price":null,"max_price":null}'
        )
        text_queries = [
            "áo khoác đi Đà Lạt dưới 500 nghìn",
            "tai nghe bluetooth chống ồn màu đen tầm 1 triệu",
            "bình giữ nhiệt inox 500ml dưới 300k",
            "kem chống nắng kiềm dầu cho da dầu dưới nửa triệu",
            "balo laptop 15 inch chống nước màu xám",
        ]

        text_latencies = []
        for idx, q in enumerate(text_queries):
            t0 = time.perf_counter()
            r = httpx.post(
                f"{base_url}/v1/chat/completions",
                json={
                    "messages": [
                        {"role": "system", "content": sys_prompt},
                        {"role": "user", "content": q},
                    ],
                    "temperature": 0.1,
                    "max_tokens": 256,
                },
                timeout=30.0,
            )
            r.raise_for_status()
            dt = round(time.perf_counter() - t0, 3)
            if idx > 0:  # warm runs
                text_latencies.append(dt)
            print(f"  Text[{idx}] {dt}s -> {r.json()['choices'][0]['message']['content'][:120]}")

        img_b64 = make_test_image_b64()
        img_queries = [
            "kiểu balo này nhưng màu xanh navy dưới 400k",
            "tìm sản phẩm giống ảnh dưới 500 nghìn",
            "kiểu túi này màu đen chống nước",
            "tìm sản phẩm tương tự ảnh này dưới nửa triệu",
        ]
        img_latencies = []
        for idx, q in enumerate(img_queries):
            t0 = time.perf_counter()
            r = httpx.post(
                f"{base_url}/v1/chat/completions",
                json={
                    "messages": [
                        {"role": "system", "content": sys_prompt},
                        {
                            "role": "user",
                            "content": [
                                {"type": "image_url", "image_url": {"url": img_b64}},
                                {"type": "text", "text": q},
                            ],
                        },
                    ],
                    "temperature": 0.1,
                    "max_tokens": 256,
                },
                timeout=45.0,
            )
            r.raise_for_status()
            dt = round(time.perf_counter() - t0, 3)
            if idx > 0:
                img_latencies.append(dt)
            print(f"  Image+Text[{idx}] {dt}s -> {r.json()['choices'][0]['message']['content'][:120]}")

        _, used_after, free_after = query_gpu_mem()
        text_p95 = max(text_latencies)
        img_p95 = max(img_latencies)
        passed = (free_after >= 512) and (text_p95 <= 10.0) and (img_p95 <= 20.0)
        res = {
            "ok": True,
            "model": model_path.name,
            "cold_start_s": cold_start_s,
            "vram_total_mib": total_vram,
            "vram_used_mib": used_after,
            "vram_free_mib": free_after,
            "text_warm_avg_s": round(statistics.mean(text_latencies), 3),
            "text_warm_p95_s": text_p95,
            "image_text_warm_avg_s": round(statistics.mean(img_latencies), 3),
            "image_text_warm_p95_s": img_p95,
            "meets_targets": passed,
        }
        print("RESULT:", json.dumps(res, ensure_ascii=False, indent=2))
        return res
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()


if __name__ == "__main__":
    m4 = ROOT / "ai_models" / "qwen3-vl-4b" / "Qwen3VL-4B-Instruct-Q4_K_M.gguf"
    p4 = ROOT / "ai_models" / "qwen3-vl-4b" / "mmproj-Qwen3VL-4B-Instruct-Q8_0.gguf"
    res = run_benchmark(m4, p4)
    out_file = ROOT / "backend" / "data" / "benchmark_qwen3vl.json"
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    sys.exit(0 if res.get("ok") else 1)
