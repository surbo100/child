#!/usr/bin/env python3
"""중복 사진 파일 정리 도구.

기능:
1) 파일명이 달라도 완전 동일한 이미지(SHA-256) 탐지
2) 파일명이 달라도 거의 동일한 이미지(dHash) 탐지
3) Google 포토(예: Takeout 다운로드 폴더)와 로컬 폴더 비교 지원
4) dry-run/삭제/이동 모드 지원
"""

from __future__ import annotations

import argparse
import hashlib
import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

try:
    from PIL import Image, ImageOps
except ImportError as exc:  # pragma: no cover
    raise SystemExit(
        "Pillow가 필요합니다.\n"
        "설치: python -m pip install pillow"
    ) from exc

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tiff", ".heic", ".heif"}


@dataclass
class DuplicateGroup:
    keeper: Path
    duplicates: List[Path]
    reason: str


def iter_images(root: Path, recursive: bool) -> Iterable[Path]:
    walker = root.rglob("*") if recursive else root.glob("*")
    for path in walker:
        if path.is_file() and path.suffix.lower() in IMAGE_EXTS:
            yield path


def sha256sum(path: Path, chunk_size: int = 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(chunk_size):
            h.update(chunk)
    return h.hexdigest()


def dhash(path: Path, size: int = 8) -> int:
    with Image.open(path) as img:
        gray = ImageOps.exif_transpose(img).convert("L").resize((size + 1, size), Image.Resampling.LANCZOS)
        pixels = list(gray.getdata())

    bits = 0
    for row in range(size):
        row_offset = row * (size + 1)
        for col in range(size):
            left = pixels[row_offset + col]
            right = pixels[row_offset + col + 1]
            bits = (bits << 1) | (1 if left > right else 0)
    return bits


def hamming_distance(a: int, b: int) -> int:
    return (a ^ b).bit_count()


def choose_keeper(paths: List[Path]) -> Path:
    # 기준: 해상도(가로*세로) -> 파일 크기 -> 파일명 오름차순
    def score(path: Path) -> Tuple[int, int, str]:
        try:
            with Image.open(path) as img:
                w, h = img.size
        except Exception:
            w, h = (0, 0)
        size = path.stat().st_size
        return (w * h, size, str(path).lower())

    return sorted(paths, key=score, reverse=True)[0]


def group_exact_duplicates(paths: List[Path]) -> List[DuplicateGroup]:
    by_hash: Dict[str, List[Path]] = {}
    for path in paths:
        try:
            key = sha256sum(path)
        except Exception:
            continue
        by_hash.setdefault(key, []).append(path)

    groups: List[DuplicateGroup] = []
    for items in by_hash.values():
        if len(items) < 2:
            continue
        keeper = choose_keeper(items)
        duplicates = [p for p in items if p != keeper]
        groups.append(DuplicateGroup(keeper=keeper, duplicates=duplicates, reason="exact-local"))
    return groups


def group_near_duplicates(paths: List[Path], threshold: int) -> List[DuplicateGroup]:
    # 간단 O(n^2) 비교. 수천 장 단위까지만 권장.
    hashes: List[Tuple[Path, int]] = []
    for p in paths:
        try:
            hashes.append((p, dhash(p)))
        except Exception:
            continue

    parent = list(range(len(hashes)))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    n = len(hashes)
    for i in range(n):
        for j in range(i + 1, n):
            if hamming_distance(hashes[i][1], hashes[j][1]) <= threshold:
                union(i, j)

    clusters: Dict[int, List[Path]] = {}
    for i, (path, _) in enumerate(hashes):
        clusters.setdefault(find(i), []).append(path)

    groups: List[DuplicateGroup] = []
    for items in clusters.values():
        if len(items) < 2:
            continue
        keeper = choose_keeper(items)
        duplicates = [p for p in items if p != keeper]
        groups.append(DuplicateGroup(keeper=keeper, duplicates=duplicates, reason="near-local"))
    return groups


def group_matches_against_reference(
    local_paths: List[Path], reference_paths: List[Path], threshold: int, skip_near: bool
) -> List[DuplicateGroup]:
    """로컬 파일을 참조(예: Google 포토 내보내기)와 비교해 중복만 추출."""
    groups: List[DuplicateGroup] = []

    ref_sha_map: Dict[str, List[Path]] = {}
    for ref in reference_paths:
        try:
            ref_sha_map.setdefault(sha256sum(ref), []).append(ref)
        except Exception:
            continue

    local_exact_matched: set[Path] = set()
    for local in local_paths:
        try:
            key = sha256sum(local)
        except Exception:
            continue
        ref_hits = ref_sha_map.get(key)
        if not ref_hits:
            continue
        keeper = choose_keeper(ref_hits)
        groups.append(DuplicateGroup(keeper=keeper, duplicates=[local], reason="exact-reference"))
        local_exact_matched.add(local)

    if skip_near:
        return groups

    ref_hashes: List[Tuple[Path, int]] = []
    for ref in reference_paths:
        try:
            ref_hashes.append((ref, dhash(ref)))
        except Exception:
            continue

    for local in local_paths:
        if local in local_exact_matched:
            continue
        try:
            local_hash = dhash(local)
        except Exception:
            continue

        best_ref: Path | None = None
        best_distance: int | None = None
        for ref_path, ref_hash in ref_hashes:
            distance = hamming_distance(local_hash, ref_hash)
            if distance <= threshold and (best_distance is None or distance < best_distance):
                best_ref = ref_path
                best_distance = distance

        if best_ref is not None:
            groups.append(DuplicateGroup(keeper=best_ref, duplicates=[local], reason="near-reference"))

    return groups


def apply_actions(groups: List[DuplicateGroup], mode: str, trash_dir: Path) -> int:
    affected = 0
    if mode == "move":
        trash_dir.mkdir(parents=True, exist_ok=True)

    for g in groups:
        for dup in g.duplicates:
            if mode == "dry-run":
                print(f"[DRY-RUN] {g.reason}: keep={g.keeper} remove={dup}")
            elif mode == "delete":
                dup.unlink(missing_ok=True)
                print(f"[DELETE] {dup}")
            elif mode == "move":
                target = trash_dir / dup.name
                base, ext = os.path.splitext(dup.name)
                i = 1
                while target.exists():
                    target = trash_dir / f"{base}_{i}{ext}"
                    i += 1
                shutil.move(str(dup), str(target))
                print(f"[MOVE] {dup} -> {target}")
            affected += 1
    return affected


def flatten(groups: List[DuplicateGroup]) -> List[Path]:
    return [p for g in groups for p in g.duplicates]


def main() -> None:
    parser = argparse.ArgumentParser(description="중복 사진 파일 정리")
    parser.add_argument("root", type=Path, help="정리할 로컬 이미지 폴더 경로")
    parser.add_argument("--recursive", action="store_true", help="하위 폴더까지 검색")
    parser.add_argument(
        "--reference-dir",
        type=Path,
        help="비교 기준 폴더 (예: Google Takeout으로 내려받은 Google 포토 폴더)",
    )
    parser.add_argument(
        "--mode",
        choices=["dry-run", "move", "delete"],
        default="dry-run",
        help="dry-run(기본): 출력만 / move: trash로 이동 / delete: 즉시 삭제",
    )
    parser.add_argument(
        "--near-threshold",
        type=int,
        default=6,
        help="유사 이미지 판별 허용 해밍 거리(기본 6, 낮을수록 엄격)",
    )
    parser.add_argument(
        "--skip-near",
        action="store_true",
        help="유사 이미지 비교를 생략하고 완전 동일 파일만 정리",
    )
    parser.add_argument(
        "--trash-dir",
        type=Path,
        default=Path("./_dedupe_trash"),
        help="mode=move일 때 이동할 폴더",
    )

    args = parser.parse_args()

    root = args.root.expanduser().resolve()
    if not root.exists() or not root.is_dir():
        raise SystemExit(f"유효한 로컬 폴더가 아닙니다: {root}")

    local_images = list(iter_images(root, args.recursive))
    if not local_images:
        print("로컬 이미지 파일을 찾지 못했습니다.")
        return

    if args.reference_dir:
        reference_dir = args.reference_dir.expanduser().resolve()
        if not reference_dir.exists() or not reference_dir.is_dir():
            raise SystemExit(f"유효한 reference 폴더가 아닙니다: {reference_dir}")

        reference_images = list(iter_images(reference_dir, True))
        if not reference_images:
            print("reference 폴더에서 이미지 파일을 찾지 못했습니다.")
            return

        groups = group_matches_against_reference(
            local_paths=local_images,
            reference_paths=reference_images,
            threshold=args.near_threshold,
            skip_near=args.skip_near,
        )

        exact_count = sum(len(g.duplicates) for g in groups if g.reason == "exact-reference")
        near_count = sum(len(g.duplicates) for g in groups if g.reason == "near-reference")
        print(f"로컬 이미지: {len(local_images)}장")
        print(f"reference 이미지: {len(reference_images)}장")
        print(f"reference와 완전 동일: {exact_count}장")
        print(f"reference와 유사 중복: {near_count}장")
    else:
        exact_groups = group_exact_duplicates(local_images)
        near_groups: List[DuplicateGroup] = []

        if not args.skip_near:
            exact_dups = set(flatten(exact_groups))
            remaining = [p for p in local_images if p not in exact_dups]
            near_groups = group_near_duplicates(remaining, args.near_threshold)

        groups = exact_groups + near_groups

        exact_count = sum(len(g.duplicates) for g in exact_groups)
        near_count = sum(len(g.duplicates) for g in near_groups)
        print(f"총 이미지: {len(local_images)}장")
        print(f"완전 동일 중복: {exact_count}장")
        print(f"유사 중복: {near_count}장")

    if not groups:
        print("정리할 중복이 없습니다.")
        return

    affected = apply_actions(groups, args.mode, args.trash_dir)
    print(f"처리 완료: {affected}개")


if __name__ == "__main__":
    main()
