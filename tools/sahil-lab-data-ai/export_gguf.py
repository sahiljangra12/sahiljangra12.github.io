"""Sahil Lab Data AI as one GGUF file, for browsers without WebGPU.

The studio runs the model with WebLLM where the browser has WebGPU. Where it does not (many phones, older laptops, some
Safari versions), it runs this GGUF copy with wllama (llama.cpp compiled to WebAssembly) on the processor instead: slower,
but the visitor's file still never leaves their device.

Steps: llama.cpp's own converter (at a pinned commit) turns the merged model into a 16-bit GGUF; llama-quantize, built
here, makes it Q4_K_M (about the size of the WebLLM copy). If that build fails, the converter's own Q8_0 is used instead
(bigger, needs no build). The file goes into the folder that is published (normally mlc/), with gguf.json describing it,
so the collector puts its address in the studio's scorecard.

    python export_gguf.py --model runs/1.5b/merged --out runs/1.5b/out/mlc --name sahil-lab-data-ai-1.5b

Needs torch and transformers (already there after training), git, and for Q4_K_M cmake and a C++ compiler."""
import argparse, json, os, shutil, subprocess, sys
from pathlib import Path

LLAMA_CPP = "https://github.com/ggml-org/llama.cpp"
LLAMA_CPP_COMMIT = "76559a2ae2a098a09386e04b0a36d6bce6d0f2d7"       # 19 Dec 2026; change on purpose, never float


def sh(cmd, cwd=None, env=None):
    print("+", cmd, flush=True)
    subprocess.run(cmd, shell=True, cwd=cwd, env=env, check=True)


def get_llama_cpp(where: Path) -> Path:
    if (where / "convert_hf_to_gguf.py").exists():
        return where
    where.mkdir(parents=True, exist_ok=True)
    sh("git init -q && git remote add origin " + LLAMA_CPP, cwd=where)
    sh(f"git fetch -q --depth 1 origin {LLAMA_CPP_COMMIT} && git checkout -q FETCH_HEAD", cwd=where)
    return where


def convert(src: Path, llama: Path, outfile: Path, outtype: str):
    env = dict(os.environ, PYTHONPATH=str(llama / "gguf-py") + os.pathsep + os.environ.get("PYTHONPATH", ""))
    sh(f'"{sys.executable}" convert_hf_to_gguf.py "{src}" --outtype {outtype} --outfile "{outfile}"', cwd=llama, env=env)


def quantize(llama: Path, f16: Path, out: Path, kind: str = "Q4_K_M") -> bool:
    try:
        build = llama / "build"
        sh(f'cmake -S . -B "{build}" -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=OFF -DLLAMA_CURL=OFF -DLLAMA_BUILD_TESTS=OFF '
           f'-DLLAMA_BUILD_SERVER=OFF -DBUILD_SHARED_LIBS=OFF', cwd=llama)
        sh(f'cmake --build "{build}" --target llama-quantize -j {os.cpu_count() or 2}', cwd=llama)
        tool = next(build.rglob("llama-quantize"))
        sh(f'"{tool}" "{f16}" "{out}" {kind}')
        return out.exists() and out.stat().st_size > 0
    except Exception as e:                                       # no compiler, or the build broke: Q8_0 instead
        print("Q4_K_M quantization failed, using Q8_0 instead:", repr(e)[:300], flush=True)
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, help="the merged Hugging Face model folder")
    ap.add_argument("--out", required=True, help="the folder that is published (the GGUF and gguf.json go in it)")
    ap.add_argument("--name", required=True, help="file name without extension, e.g. sahil-lab-data-ai-1.5b")
    ap.add_argument("--work", default="/tmp/gguf-work")
    a = ap.parse_args()
    src, out, work = Path(a.model), Path(a.out), Path(a.work)
    out.mkdir(parents=True, exist_ok=True); work.mkdir(parents=True, exist_ok=True)
    subprocess.run(f'"{sys.executable}" -m pip install --quiet "sentencepiece>=0.1.98,<0.3.0" "protobuf>=4.21.0,<5.0.0"', shell=True)
    llama = get_llama_cpp(work / "llama.cpp")
    f16 = work / f"{a.name}-f16.gguf"
    convert(src, llama, f16, "f16")
    quant, final = "q4_k_m", out / f"{a.name}-q4_k_m.gguf"
    if not quantize(llama, f16, final):
        quant, final = "q8_0", out / f"{a.name}-q8_0.gguf"
        convert(src, llama, final, "q8_0")
    f16.unlink(missing_ok=True)
    size = final.stat().st_size
    info = {"file": final.name, "quant": quant, "bytes": size, "llama_cpp": LLAMA_CPP_COMMIT,
            "download": f"about {size / 1e9:.1f} GB" if size >= 1e9 else f"about {round(size / 1e6, -1):.0f} MB"}
    (out / "gguf.json").write_text(json.dumps(info, indent=1))
    print(json.dumps(info, indent=1))


if __name__ == "__main__":
    main()
