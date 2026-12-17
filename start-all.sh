#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REBUILD_BACKEND=false

for arg in "$@"; do
  case "$arg" in
    --build|-b) REBUILD_BACKEND=true ;;
  esac
done

PIDS=()

cleanup() {
  echo ""
  echo "Đang dừng tất cả dịch vụ SoulSpace..."
  for pid in "${PIDS[@]:-}"; do
    if kill -0 "$pid" 2>/dev/null; then
      kill "$pid" 2>/dev/null || true
    fi
  done
  wait 2>/dev/null || true
  echo "Đã dừng xong."
}
trap cleanup INT TERM EXIT

echo "=== SoulSpace Local Runner ==="

# 1. Khởi động PostgreSQL qua Docker nếu user có quyền docker
if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
  echo "[1/5] Đang đảm bảo PostgreSQL (Docker) đang chạy..."
  (cd "$ROOT_DIR" && docker compose --env-file .env.docker up -d postgres)
else
  echo "[1/5] Bỏ qua Docker tự động (nếu PostgreSQL chưa chạy, hãy chạy: sudo docker compose --env-file .env.docker up -d postgres)"
fi

# 2. Build Backend JAR nếu chưa có hoặc có cờ --build
JAR_PATH="$ROOT_DIR/soulspace/target/soulspace-0.0.1-SNAPSHOT.jar"
if [ "$REBUILD_BACKEND" = true ] || [ ! -f "$JAR_PATH" ]; then
  echo "[2/5] Đang đóng gói Spring Boot Backend..."
  (cd "$ROOT_DIR/soulspace" && ./mvnw -DskipTests -Dmaven.jar.forceCreation=true package)
fi

# Đọc MODERATION_URL từ .env.docker (nếu có dán link Colab GPU)
ENV_MODERATION_URL=""
if [ -f "$ROOT_DIR/.env.docker" ]; then
  ENV_MODERATION_URL="$(awk -F= '/^MODERATION_URL=/{sub(/^[^=]*=/,""); gsub(/^[ \t]+|[ \t\r]+$/,""); sub(/\/+$/,""); print; exit}' "$ROOT_DIR/.env.docker")"
fi
MODERATION_URL="${MODERATION_URL:-$ENV_MODERATION_URL}"

echo "[2/5] Khởi chạy Spring Boot Backend (http://127.0.0.1:8080)..."
SPRING_ARGS=(--spring.profiles.active=db-local,web-local)
if [ -n "$MODERATION_URL" ]; then
  SPRING_ARGS+=(--soulspace.moderation.url="$MODERATION_URL")
fi
(cd "$ROOT_DIR/soulspace" && exec java -jar "$JAR_PATH" "${SPRING_ARGS[@]}") \
  > "$ROOT_DIR/.tmp/backend.log" 2>&1 &
PIDS+=($!)

# 3. Khởi chạy Python Moderation ML Service (dùng Colab nếu có MODERATION_URL, ngược lại chạy local 8012)
if [ -n "$MODERATION_URL" ]; then
  echo "[3/5] Dùng Moderation ML từ xa (MODERATION_URL=$MODERATION_URL), bỏ qua chạy local 8012."
elif [ -x "$ROOT_DIR/ML/content-moderation/.venv/bin/uvicorn" ]; then
  echo "[3/5] Khởi chạy Moderation ML Service (http://127.0.0.1:8012)..."
  (cd "$ROOT_DIR/ML/content-moderation" && exec .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8012) \
    > "$ROOT_DIR/.tmp/moderation-ml.log" 2>&1 &
  PIDS+=($!)
else
  echo "[3/5] Chưa thấy .venv tại ML/content-moderation (bỏ qua Moderation ML Service)."
fi

# 4. Khởi chạy Frontend người dùng (port 5173)
echo "[4/5] Khởi chạy Frontend người dùng (http://localhost:5173)..."
(cd "$ROOT_DIR/frontend" && exec npm run dev) \
  > "$ROOT_DIR/.tmp/frontend.log" 2>&1 &
PIDS+=($!)

# 5. Khởi chạy Frontend Admin (port 5174)
echo "[5/5] Khởi chạy Frontend Admin (http://localhost:5174)..."
(cd "$ROOT_DIR/frontend-admin" && exec npm run dev) \
  > "$ROOT_DIR/.tmp/frontend-admin.log" 2>&1 &
PIDS+=($!)

echo ""
echo "Đang chờ Spring Boot Backend khởi động hoàn tất..."
for _ in $(seq 1 30); do
  if curl -fsS http://127.0.0.1:8080/actuator/health >/dev/null 2>&1; then
    echo "Backend đã sẵn sàng (UP)!"
    break
  fi
  sleep 1
done

echo ""
echo "Tất cả dịch vụ đã được khởi chạy!"
echo "  - Frontend người dùng : http://localhost:5173/"
echo "  - Frontend Admin      : http://localhost:5174/#/dashboard"
echo "  - Backend Spring Boot : http://127.0.0.1:8080/actuator/health"
echo "  - Moderation ML       : ${MODERATION_URL:-http://127.0.0.1:8012/health}"
echo ""
echo "Xem log chi tiết trong thư mục .tmp/ (backend.log, frontend.log, frontend-admin.log, moderation-ml.log)."
echo "Nhấn Ctrl+C để dừng toàn bộ dịch vụ cùng lúc."

wait
