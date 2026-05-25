import imaplib, requests

GMAIL_USER = 'bobaobao2013@gmail.com'
APP_PASS = 'dricmlrsepctcvpm'
FB_URL = 'https://realtime-database-bee52-default-rtdb.asia-southeast1.firebasedatabase.app'

def fast_delete():
    print("🧹 Đang dọn dẹp hệ thống...")
    # Xóa Firebase
    requests.delete(f"{FB_URL}/messages.json")
    # Xóa Gmail
    try:
        mail = imaplib.IMAP4_SSL("imap.gmail.com")
        mail.login(GMAIL_USER, APP_PASS)
        mail.select("inbox")
        status, response = mail.search(None, "ALL")
        if response[0]:
            for num in response[0].split():
                mail.store(num, '+FLAGS', '\\Deleted')
            mail.expunge()
        mail.logout()
        print("✅ Đã dọn sạch Gmail và Firebase.")
    except Exception as e:
        print(f"❌ Lỗi: {e}")

if __name__ == "__main__":
    fast_delete()