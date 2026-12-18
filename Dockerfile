FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# код дашборда и Profile Builder (расчёт экспертизы для синтетических данных)
COPY . /app
ENV PROFILE_BUILDER_SRC=/app/profile_builder/src

EXPOSE 8000
CMD ["sh", "-c", "python manage.py migrate --noinput && python manage.py collectstatic --noinput && gunicorn dashboard_site.wsgi:application --chdir src --bind 0.0.0.0:8000"]
