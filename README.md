This is a [Next.js](https://nextjs.org) project bootstrapped with [`create-next-app`](https://nextjs.org/docs/app/api-reference/cli/create-next-app).

## Getting Started

First, run the development server:

```bash
npm run dev
# or
yarn dev
# or
pnpm dev
# or
bun dev
```

Open [http://localhost:3000](http://localhost:3000) with your browser to see the result.

You can start editing the page by modifying `app/page.tsx`. The page auto-updates as you edit the file.

This project uses [`next/font`](https://nextjs.org/docs/app/building-your-application/optimizing/fonts) to automatically optimize and load [Geist](https://vercel.com/font), a new font family for Vercel.

## Learn More

To learn more about Next.js, take a look at the following resources:

- [Next.js Documentation](https://nextjs.org/docs) - learn about Next.js features and API.
- [Learn Next.js](https://nextjs.org/learn) - an interactive Next.js tutorial.

You can check out [the Next.js GitHub repository](https://github.com/vercel/next.js) - your feedback and contributions are welcome!

## Deploy on Vercel

The easiest way to deploy your Next.js app is to use the [Vercel Platform](https://vercel.com/new?utm_medium=default-template&filter=next.js&utm_source=create-next-app&utm_campaign=create-next-app-readme) from the creators of Next.js.

Check out our [Next.js deployment documentation](https://nextjs.org/docs/app/building-your-application/deploying) for more details.

## 중복 사진 정리 스크립트

파일명이 달라도 이미지가 중복인지 판단해 정리하려면 `scripts/dedupe_images.py`를 사용하세요.

### 1) 준비

```bash
python -m pip install pillow
```

### 2) 안전 점검 (dry-run)

```bash
python scripts/dedupe_images.py /path/to/photos --recursive --mode dry-run
```

### 3) 휴지통 폴더로 이동

```bash
python scripts/dedupe_images.py /path/to/photos --recursive --mode move --trash-dir /path/to/_dedupe_trash
```

### 4) 즉시 삭제 (주의)

```bash
python scripts/dedupe_images.py /path/to/photos --recursive --mode delete
```

### 동작 방식

- **완전 동일 중복**: 파일 내용 SHA-256 해시가 같은 이미지
- **유사 중복**: dHash 기반 해밍 거리 비교 (`--near-threshold`, 기본 6)
- **보관 파일 선택 기준**: 해상도 → 파일 크기 → 파일명 순

대량(수만 장) 이미지에서는 유사 비교(`--skip-near` 미사용)가 느릴 수 있으니, 먼저 `--skip-near`로 완전 동일 중복만 정리한 뒤 배치 단위로 실행하는 것을 권장합니다.

## Google 포토 업로드본과 내 하드디스크 이미지 비교

Google 포토 API만으로는 원본 바이트를 직접 대량 비교하기 번거로우므로, 보통 **Google Takeout으로 사진을 먼저 내려받아 reference 폴더로 사용**하는 방식이 가장 안정적입니다.

### 1) Google 포토 내보내기 준비

1. [Google Takeout](https://takeout.google.com/)에서 Google 포토를 내보내기
2. 압축을 해제해서 예: `/data/google_takeout_photos` 폴더 준비

### 2) 내 로컬 폴더를 reference(구글포토)와 비교 (안전 점검)

```bash
python scripts/dedupe_images.py /data/my_local_photos \
  --recursive \
  --reference-dir /data/google_takeout_photos \
  --mode dry-run
```

### 3) reference와 겹치는 로컬 파일만 휴지통으로 이동

```bash
python scripts/dedupe_images.py /data/my_local_photos \
  --recursive \
  --reference-dir /data/google_takeout_photos \
  --mode move \
  --trash-dir /data/_dedupe_trash
```

### 동작 포인트

- `--reference-dir`를 주면 **로컬 폴더(root) 파일만 정리 대상**입니다.
- 즉, Google Takeout 폴더(reference)는 삭제/이동 대상이 아닙니다.
- 기준:
  - `exact-reference`: SHA-256이 동일한 파일
  - `near-reference`: dHash 유사 파일 (`--near-threshold`로 민감도 조절)

## GUI로 사용하기

CLI가 익숙하지 않다면 GUI 실행 파일을 사용하세요.

```bash
python scripts/dedupe_images_gui.py
```

GUI에서 아래 항목을 입력/선택하면 됩니다.

- 로컬 이미지 폴더(필수)
- reference 폴더(선택, Google Takeout 폴더)
- 모드(`dry-run`, `move`, `delete`)
- 유사 판별 임계값
- `--recursive`, `--skip-near` 체크
- `move` 모드일 때 휴지통 폴더

실행 버튼을 누르면 내부적으로 `scripts/dedupe_images.py`를 호출하고 결과 로그를 화면에 표시합니다.

## Windows에서 .py를 바로 실행 가능한 .exe로 변환

### 1) 준비 (Windows PowerShell / CMD)

```bash
py -m pip install --upgrade pip
py -m pip install pyinstaller pillow
```

### 2) 자동 빌드 스크립트 실행

```bash
scripts\build_windows_exe.bat
```

빌드가 성공하면 아래 파일이 생성됩니다.

- `dist\dedupe_images_cli.exe` (CLI 버전)
- `dist\dedupe_images_gui.exe` (GUI 버전)

### 3) 수동 빌드(원할 때)

```bash
py -m PyInstaller --noconfirm --clean --name dedupe_images_cli --onefile scripts\dedupe_images.py
py -m PyInstaller --noconfirm --clean --name dedupe_images_gui --onefile --windowed --add-data "scripts\dedupe_images.py;." scripts\dedupe_images_gui.py
```

> GUI exe는 내부적으로 `dedupe_images.py`를 함께 번들링해서 실행합니다.
