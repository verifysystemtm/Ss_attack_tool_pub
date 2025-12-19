import socket
import threading
import time
import sys

# Global sayıcılar
total_requests_sent = 0
total_successful_connections = 0
total_timeouts = 0
total_connection_refused = 0
total_other_errors = 0
stop_event = threading.Event()

# Kullanıcıdan alınan değişkenler
TARGET_HOST = ""
TARGET_PORT = 0
THREAD_COUNT = 0
DURATION = 0

def parse_and_validate_input(ip_port_str, threads_str, duration_str):
    """Verilen girdileri ayrıştırır ve geçerliliklerini kontrol eder."""
    global TARGET_HOST, TARGET_PORT, THREAD_COUNT, DURATION
    
    try:
        # 1. IP:PORT ayrıştırma
        if ':' not in ip_port_str:
            print("Hata: İlk kısım 'IP:PORT' formatında olmalıdır.")
            return False
            
        TARGET_HOST, port_str = ip_port_str.split(':')
        TARGET_PORT = int(port_str)
        
        # 2. Thread sayısı
        THREAD_COUNT = int(threads_str)
        
        # 3. Süre
        DURATION = int(duration_str)
        
        # Değer kontrolü
        if not (1 <= TARGET_PORT <= 65535 and THREAD_COUNT > 0 and DURATION > 0 and TARGET_HOST):
            print("Hata: Port (1-65535), Thread (>0) ve Süre (>0) pozitif sayılar olmalıdır.")
            return False
        
        return True # Başarılı doğrulama
        
    except ValueError:
        print("Hata: Port, Thread veya Süre için geçerli sayılar girmelisiniz.")
        return False
    except Exception as e:
        print(f"Bilinmeyen ayrıştırma hatası: {e}")
        return False

def get_user_input_interactive():
    """Kullanıcıdan tek bir satırda etkileşimli girdi alır."""
    print("--- 🛠️ TCP Yük Testi Yapılandırması (Etkileşimli Mod) ---")
    print("Lütfen testi başlatmak için bilgileri tek bir satırda girin.")
    print("Format: IP:PORT Thread_Sayısı Süre(sn)  (Örn: 127.0.0.1:80 100 60)")
    
    while True:
        user_input = input("Girdi: ").strip()
        parts = user_input.split()
        
        if len(parts) != 3:
            print("Hata: Girdi formatı 'IP:PORT Thread_Sayısı Süre(sn)' olmalıdır. Lütfen kontrol edin.")
            continue
            
        if parse_and_validate_input(parts[0], parts[1], parts[2]):
            break

def tcp_worker():
    """Her bir iş parçacığı için bağlantı kurma ve veri gönderme işlevi."""
    global total_requests_sent, total_successful_connections
    global total_timeouts, total_connection_refused, total_other_errors 

    request = f"GET / HTTP/1.1\r\nHost: {TARGET_HOST}\r\n\r\n".encode('utf-8')
    
    # 

    while not stop_event.is_set():
        s = None
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(1)

            s.connect((TARGET_HOST, TARGET_PORT))
            total_successful_connections += 1

            s.sendall(request)
            total_requests_sent += 1

        except socket.timeout:
            total_timeouts += 1
        except ConnectionRefusedError:
            total_connection_refused += 1
        except Exception:
            total_other_errors += 1
        finally:
            if s:
                s.close()
            time.sleep(0.01)

def main():
    """Ana program akışı."""
    
    # --- Argüman Kontrolü ---
    if len(sys.argv) == 4:
        # Argümanlı kullanım: sys.argv[0] = script adı
        ip_port_str = sys.argv[1]
        threads_str = sys.argv[2]
        duration_str = sys.argv[3]
        
        if not parse_and_validate_input(ip_port_str, threads_str, duration_str):
            print("\nArgümanlar hatalı. Etkileşimli moda geçiliyor veya program sonlandırılıyor.")
            print("Kullanım: python script_adi.py IP:PORT THREAD SÜRE")
            sys.exit(1)
    
    elif len(sys.argv) > 1:
        # Yanlış sayıda argüman verilmiş
        print("Hata: Yanlış sayıda argüman girdiniz.")
        print("Kullanım: python script_adi.py IP:PORT THREAD SÜRE")
        print("Örn: python script_adi.py 127.0.0.1:80 100 60")
        sys.exit(1)
        
    else:
        # Argüman verilmemiş, etkileşimli moda geç
        get_user_input_interactive()
    
    # --- Test Başlangıcı ---
    
    print("-" * 90)
    print("AYARLAR ONAYLANDI. TEST BAŞLATILIYOR...")
    print(f"-> Hedef: {TARGET_HOST}:{TARGET_PORT} | Thread Sayısı: {THREAD_COUNT} | Toplam Süre: {DURATION} saniye")
    print("-" * 90)
    
    threads = []
    for _ in range(THREAD_COUNT):
        t = threading.Thread(target=tcp_worker)
        t.daemon = True 
        t.start()
        threads.append(t)

    # --- Anlık İzleme Döngüsü ---
    start_time = time.time()
    last_update_time = start_time
    last_requests_sent = 0

    while time.time() - start_time < DURATION:
        current_time = time.time()
        elapsed = int(current_time - start_time)
        
        if (current_time - last_update_time) >= 1:
            time_delta = current_time - last_update_time
            
            # Son 1 saniyedeki Başarılı Hızlar
            current_requests = total_requests_sent - last_requests_sent
            req_per_sec = current_requests / time_delta
            
            # Konsol çıktısı
            sys.stdout.write(
                f"\rSüre: {elapsed}/{DURATION}s | Başarılı İstek/s: {req_per_sec:.2f} RPS | "
                f"Toplam Başarılı: {total_requests_sent} | "
                f"Zaman Aşımı: {total_timeouts} | "
                f"Bağlantı Reddi: {total_connection_refused} | "
                f"Diğer Hata: {total_other_errors}"
            )
            sys.stdout.flush()
            
            last_update_time = current_time
            last_requests_sent = total_requests_sent
        
        time.sleep(0.1)

    # --- Test Sonu ---
    stop_event.set()
    sys.stdout.write("\n") 
    print("Test Süresi Doldu. İş parçacıkları sonlandırılıyor...")

    for t in threads:
        if t.is_alive():
            t.join(timeout=1) 

    # --- Sonuçları Göster ---
    total_time = DURATION
    total_attempts = total_requests_sent + total_timeouts + total_connection_refused + total_other_errors
    
    print("-" * 90)
    print("--- ✅ Test Sonuçları Özeti ---")
    print(f"Hedef: {TARGET_HOST}:{TARGET_PORT}")
    print(f"Toplam Süre: {total_time} saniye")
    
    print("\n### Başarı Metrikleri")
    print(f"Toplam Başarılı İstek Sayısı: {total_requests_sent}")
    if total_time > 0:
        rps_avg = total_requests_sent / total_time
        print(f"Ortalama İstek/Saniye (RPS): {rps_avg:.2f}")
    
    print("\n### Hata Metrikleri")
    print(f"Toplam Deneme Sayısı: {total_attempts}")
    print(f"Toplam Başarısız Deneme: {total_timeouts + total_connection_refused + total_other_errors}")

    if total_attempts > 0:
        success_rate = (total_requests_sent / total_attempts) * 100
        timeout_rate = (total_timeouts / total_attempts) * 100
        refused_rate = (total_connection_refused / total_attempts) * 100
        other_rate = (total_other_errors / total_attempts) * 100
        
        print(f"Başarı Oranı: %{success_rate:.2f}")
        print(f"|--- Zaman Aşımı (socket.timeout): {total_timeouts} (%{timeout_rate:.2f})")
        print(f"|--- Bağlantı Reddi (ConnectionRefusedError): {total_connection_refused} (%{refused_rate:.2f})")
        print(f"|--- Diğer Hatalar: {total_other_errors} (%{other_rate:.2f})")
    
    print("-" * 90)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nTest Kullanıcı Tarafından Erken Durduruldu.")
        stop_event.set()
        time.sleep(1.5) 
        sys.exit(0)
      
