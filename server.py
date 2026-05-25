import imaplib, email, requests, time, ssl, base64, sys, threading, os
from bs4 import BeautifulSoup
from email.header import decode_header
from concurrent.futures import ThreadPoolExecutor

# --- CẤU HÌNH HỆ THỐNG ---
GMAIL_USER = 'bobaobao2013@gmail.com'
APP_PASS = 'dricmlrsepctcvpm'
FB_URL = 'https://realtime-database-bee52-default-rtdb.asia-southeast1.firebasedatabase.app'

sys.setrecursionlimit(20000)
processed_ids = set()
executor = ThreadPoolExecutor(max_workers=20) 

def decode_mime_words(s):
    if not s: return ""
    try:
        decoded_words = decode_header(s)
        parts = []
        for word, encoding in decoded_words:
            if isinstance(word, bytes):
                parts.append(word.decode(encoding or 'utf-8', errors='ignore'))
            else:
                parts.append(word)
        return "".join(parts)
    except: return s

def get_full_content(msg):
    """Vét sạch: Mảng tất cả ảnh, Mảng tất cả nút bấm và Nội dung"""
    all_images = []
    all_links = []
    verify_link = ""
    full_body = ""
    cid_map = {}

    try:
        # Bước 1: Quét tất cả các part để tìm ảnh đính kèm (CID)
        for part in msg.walk():
            content_type = part.get_content_type()
            if "image" in content_type:
                raw_data = part.get_payload(decode=True)
                if raw_data:
                    b64 = base64.b64encode(raw_data).decode()
                    img_data = f"data:{content_type};base64,{b64}"
                    cid = part.get('Content-ID')
                    if cid:
                        cid_map[cid.strip('<>')] = img_data
                    all_images.append(img_data)

        # Bước 2: Quét nội dung HTML để lấy ảnh từ web và toàn bộ link
        if msg.is_multipart():
            for part in msg.walk():
                if part.get_content_type() == 'text/html':
                    html = part.get_payload(decode=True).decode(errors='ignore')
                    soup = BeautifulSoup(html, 'lxml')
                    
                    # Lấy text preview
                    full_body = soup.get_text(separator=' ', strip=True)[:300]

                    # Vét toàn bộ ảnh trong thẻ <img>
                    for img in soup.find_all('img', src=True):
                        src = img['src']
                        if src.startswith('http'):
                            if src not in all_images: all_images.append(src)
                        elif src.startswith('cid:'):
                            c_id = src.replace('cid:', '')
                            if c_id in cid_map and cid_map[c_id] not in all_images:
                                all_images.append(cid_map[c_id])

                    # Vét toàn bộ các nút bấm/đường link
                    for a in soup.find_all('a', href=True):
                        text = a.get_text().strip()
                        url = a['href']
                        if len(text) > 1 and url.startswith('http'):
                            all_links.append({"text": text, "url": url})
                            # Tìm link chính (Verify)
                            if not verify_link and any(k in text.lower() for k in ['verify', 'xác minh', 'confirm', 'tại đây', 'click']):
                                verify_link = url
                                
                elif part.get_content_type() == 'text/plain' and not full_body:
                    full_body = part.get_payload(decode=True).decode(errors='ignore')
        else:
            full_body = msg.get_payload(decode=True).decode(errors='ignore')
            
    except Exception as e:
        print(f"Lỗi phân tích mail: {e}")

    # Loại bỏ ảnh trùng lặp
    all_images = list(dict.fromkeys(all_images))
    return all_images, full_body.strip(), verify_link, all_links

def fast_push(payload):
    try:
        msg_id = f"msg_{int(time.time()*1000)}"
        r = requests.put(f"{FB_URL}/messages/{msg_id}.json", json=payload, timeout=10)
        if r.status_code == 200:
            print(f"✅ Đã tải lên: {payload['s']} | Ảnh: {len(payload['imgs'])} | Nút: {len(payload['links'])}")
    except Exception as e:
        print(f"❌ Lỗi Firebase: {e}")

def process_mail():
    print(f"🚀 [SERVER KENYUKO] Đang quét full nội dung...")
    context = ssl.create_default_context()
    
    while True:
        try:
            mail = imaplib.IMAP4_SSL("imap.gmail.com", 993, ssl_context=context)
            mail.login(GMAIL_USER, APP_PASS)
            
            while True:
                mail.select("inbox")
                mail.noop()
                status, response = mail.search(None, 'UNSEEN')
                
                if status == 'OK' and response[0]:
                    for num in response[0].split():
                        if num in processed_ids: continue
                        
                        _, data = mail.fetch(num, "(RFC822)")
                        msg = email.message_from_bytes(data[0][1])
                        
                        imgs, body, v_link, links = get_full_content(msg)
                        
                        payload = {
                            "f": decode_mime_words(msg.get("From")),
                            "s": decode_mime_words(msg.get("Subject")),
                            "b": body,
                            "imgs": imgs,      # Danh sách ảnh (Mới)
                            "v": v_link,       # Link Verify chính
                            "links": links,    # Danh sách toàn bộ nút (Mới)
                            "t": time.strftime("%H:%M:%S %d/%m")
                        }
                        
                        executor.submit(fast_push, payload)
                        processed_ids.add(num)
                        mail.store(num, '+FLAGS', '\\Seen')

                requests.patch(f"{FB_URL}/server_status.json", json={"st": "Live", "p": time.time()}, timeout=1)
                time.sleep(1) 
                if len(processed_ids) > 500: processed_ids.clear()
        except:
            time.sleep(5)

if __name__ == "__main__":
    t = threading.Thread(target=process_mail, daemon=True)
    t.start()
    try:
        input()
        os._exit(0)
    except:
        os._exit(0)