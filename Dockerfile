FROM python:3.9-slim 
 
WORKDIR /app 
 
 
COPY requirements.txt . 
 
RUN pip install --no-cache-dir -r requirements.txt 
 
COPY app_complete.py . 
 
# Create models directory if it doesn't exist 
RUN mkdir -p models instance 
 
EXPOSE 8080 
 
ENV PORT=8080 
ENV FLASK_ENV=production 
 
CMD ["gunicorn", "--bind", "0.0.0.0:8080", "app_complete:app"] 
