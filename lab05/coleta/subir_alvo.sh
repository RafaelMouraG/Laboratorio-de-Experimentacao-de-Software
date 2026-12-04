#!/usr/bin/env bash
# Sobe o alvo do pentest: uma cópia local e isolada do backend do VocabKids.
#
# Banco próprio (vocabkids_pentest), migrations, seeds de demonstração e uvicorn em 127.0.0.1:8000.
# Segredos de teste gerados na hora, nunca os de produção. Nada aqui toca a produção nem o banco de
# desenvolvimento. Autorizado: o app é do grupo (ver README, seção de ética).
#
# Uso:  VOCABKIDS_BACKEND=/caminho/para/VocabKids/backend  bash lab05/coleta/subir_alvo.sh
# Sem a variável, assume o repo VocabKids irmão deste (../VocabKids/backend).
set -euo pipefail

AQUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LAB05="$(cd "$AQUI/.." && pwd)"
REPO="$(cd "$LAB05/../.." && pwd)"
BACKEND="${VOCABKIDS_BACKEND:-$REPO/../VocabKids/backend}"
PGHOST="${PGHOST:-localhost}"
PGPORT="${PGPORT:-5432}"
PGSUPER="${PGSUPER:-postgres}"
BANCO="vocabkids_pentest"

if [ ! -d "$BACKEND" ]; then
  echo "backend não encontrado em $BACKEND — defina VOCABKIDS_BACKEND" >&2
  exit 1
fi

echo "[1/5] banco $BANCO (isolado)"
psql -h "$PGHOST" -U "$PGSUPER" -p "$PGPORT" -d postgres -tAc \
  "SELECT 1 FROM pg_database WHERE datname='$BANCO'" | grep -q 1 \
  || psql -h "$PGHOST" -U "$PGSUPER" -p "$PGPORT" -d postgres -c "CREATE DATABASE $BANCO"

echo "[2/5] .env de teste (gitignored; segredos gerados agora)"
cat > "$BACKEND/.env" <<EOF
DATABASE_URL=postgresql+asyncpg://$PGSUPER@$PGHOST:$PGPORT/$BANCO
APP_ENV=dev
JWT_SECRET=$(openssl rand -hex 32)
JWT_TTL_HORAS=720
REVENUECAT_WEBHOOK_SECRET=lab05-webhook-secret-teste
OPENAI_API_KEY=sk-lab05-dummy-nao-usar
RATE_LIMIT_HABILITADO=true
CORS_ORIGINS=http://localhost:8080
EOF

echo "[3/5] migrations + seeds"
cd "$BACKEND"
uv run alembic upgrade head >/dev/null
for s in seed_vocabulario seed_trilha seed_temas seed_demo; do uv run python -m "app.$s" >/dev/null; done

echo "[4/5] uvicorn em 127.0.0.1:8000"
pkill -f "uvicorn app.main:app" 2>/dev/null || true
sleep 1
nohup uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 > /tmp/lab05_uvicorn.log 2>&1 &
disown
for _ in $(seq 1 30); do curl -sf http://127.0.0.1:8000/health >/dev/null 2>&1 && break; sleep 1; done

echo "[5/5] openapi.json -> lab05/data/"
mkdir -p "$LAB05/data"
curl -s http://127.0.0.1:8000/openapi.json -o "$LAB05/data/openapi.json"
echo "alvo no ar: $(curl -s http://127.0.0.1:8000/health) ($(jq '.paths|length' "$LAB05/data/openapi.json") rotas)"
