from concurrent.futures import ThreadPoolExecutor
from shutil import copyfileobj
from urllib.request import urlopen

from catalog import COMMON_FILES, MODELS, MODELS_DIR


def install(model_id):
    spec = MODELS[model_id]
    url = f'https://huggingface.co/{spec["repo"]}/resolve/{spec["revision"]}'
    for name in (*spec["files"], *COMMON_FILES):
        target = MODELS_DIR / model_id / name
        size = spec["weight_bytes"] if name == "model.safetensors" else None
        if target.is_file() and (size is None or target.stat().st_size == size):
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        partial = target.with_name(target.name + ".part")
        print(f"{model_id}: {name}", flush=True)
        try:
            with urlopen(f"{url}/{name}", timeout=90) as response, partial.open("wb") as file:
                copyfileobj(response, file, length=1024 * 1024)
            if size is not None and partial.stat().st_size != size:
                raise IOError(f"Unexpected size for {name}")
            partial.replace(target)
        finally:
            partial.unlink(missing_ok=True)
    print(f"{model_id}: installed", flush=True)


if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(install, MODELS))
