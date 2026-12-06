import shutil
from pathlib import Path

root = Path("data/lfw_home/lfw_funneled")
out = Path("sample")
people = [p for p in sorted(root.iterdir())
          if p.is_dir() and len(list(p.glob("*.jpg"))) >= 10][:50]
for p in people:
    (out / p.name).mkdir(parents=True, exist_ok=True)
    for img in sorted(p.glob("*.jpg"))[:10]:
        shutil.copy(img, out / p.name / img.name)
print(len(people), "people copied")