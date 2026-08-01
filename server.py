#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import json
import sqlite3
import datetime
import hashlib
from flask import Flask, request, jsonify
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

DB_PATH = "licenses.db"

# ========== تهيئة قاعدة البيانات ==========
def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS licenses (
            code TEXT PRIMARY KEY,
            expiry TEXT NOT NULL,
            signature TEXT NOT NULL,
            telegram_id TEXT NOT NULL,
            token TEXT NOT NULL,
            created_at TEXT NOT NULL,
            activated_at TEXT,
            status TEXT DEFAULT 'active'
        )
    ''')
    conn.commit()
    conn.close()

init_db()

# ========== دوال مساعدة ==========
def is_expired(expiry_str):
    try:
        expiry = datetime.datetime.strptime(expiry_str, "%Y-%m-%d %H:%M:%S")
        return datetime.datetime.now() > expiry
    except:
        return True

# ========== API Endpoints ==========

@app.route('/')
def home():
    return "✅ Time Locker Server is running!"

@app.route('/register_license', methods=['POST'])
def register_license():
    """تسجيل ترخيص جديد مع توكن وإيدي"""
    data = request.json
    code = data.get('code')
    expiry = data.get('expiry')
    signature = data.get('signature')
    telegram_id = data.get('telegram_id')
    token = data.get('token')
    
    if not code or not expiry or not signature or not telegram_id or not token:
        return jsonify({"error": "Missing fields: code, expiry, signature, telegram_id, token"}), 400
    
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    # التحقق من عدم وجود الكود مكرراً
    c.execute("SELECT code FROM licenses WHERE code = ?", (code,))
    if c.fetchone():
        conn.close()
        return jsonify({"error": "Code already exists"}), 400
    
    now = datetime.datetime.now().isoformat()
    c.execute(
        "INSERT INTO licenses (code, expiry, signature, telegram_id, token, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (code, expiry, signature, telegram_id, token, now)
    )
    conn.commit()
    conn.close()
    
    return jsonify({
        "message": "License registered successfully",
        "code": code,
        "expiry": expiry,
        "telegram_id": telegram_id,
        "token": token
    }), 201

@app.route('/verify_license', methods=['POST'])
def verify_license():
    """التحقق من صحة الترخيص (مع تحقق التوكن والإيدي)"""
    data = request.json
    code = data.get('code')
    telegram_id = data.get('telegram_id')
    token = data.get('token')
    
    if not code or not telegram_id or not token:
        return jsonify({"error": "Missing code, telegram_id, or token"}), 400
    
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT expiry, signature, status, telegram_id, token FROM licenses WHERE code = ?", (code,))
    row = c.fetchone()
    conn.close()
    
    if not row:
        return jsonify({"error": "Invalid license code"}), 403
    
    expiry_str, signature, status, db_telegram_id, db_token = row
    
    if status != 'active':
        return jsonify({"error": "License is deactivated"}), 403
    
    # التحقق من التوكن والإيدي
    if db_telegram_id != str(telegram_id) or db_token != str(token):
        return jsonify({"error": "Invalid telegram_id or token"}), 403
    
    if is_expired(expiry_str):
        return jsonify({"error": "License expired"}), 403
    
    return jsonify({
        "status": "valid",
        "expiry": expiry_str,
        "signature": signature,
        "message": "License is valid"
    })

@app.route('/list_licenses', methods=['GET'])
def list_licenses():
    """عرض جميع التراخيص (للمطور فقط)"""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT code, expiry, status, telegram_id, token, created_at, activated_at FROM licenses")
    rows = c.fetchall()
    conn.close()
    
    result = []
    for row in rows:
        result.append({
            "code": row[0],
            "expiry": row[1],
            "status": row[2],
            "telegram_id": row[3],
            "token": row[4],
            "created_at": row[5],
            "activated_at": row[6]
        })
    return jsonify(result)

@app.route('/revoke_license', methods=['POST'])
def revoke_license():
    """إلغاء ترخيص (للمطور فقط)"""
    data = request.json
    code = data.get('code')
    
    if not code:
        return jsonify({"error": "Missing code"}), 400
    
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("UPDATE licenses SET status = 'revoked' WHERE code = ?", (code,))
    if c.rowcount == 0:
        conn.close()
        return jsonify({"error": "License not found"}), 404
    conn.commit()
    conn.close()
    
    return jsonify({"message": "License revoked successfully"})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)