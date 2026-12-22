# Ad Soyad: Bilal Özyılmaz
# Okul Numarası: [Kendi okul numaranızı yazınız]

rakamlar = "0123456789"
harfler = "abcçdefgğhıijklmnoöprsştuüvyzABCÇDEFGĞHIİJKLMNOÖPRSŞTUÜVYZ "


def isim_al(mesaj):
    while True:
        isim = input(mesaj)
        harf_var = 0
        for karakter in isim:
            if karakter in harfler:
                if karakter != " ":
                    harf_var = 1
            else:
                print("Yalnızca harf ve boşluk kullanınız.")
                break
        else:
            if harf_var == 1:
                return isim
            print("Bu alan boş bırakılamaz.")


def rakam_mi(metin):
    if metin == "":
        return 0
    for karakter in metin:
        if karakter in rakamlar:
            continue
        else:
            return 0
    return 1


# Doğrulama kuralı: Okul numarasındaki rakamların toplamını döndürür.
def dogrulama(okul_numarasi):
    toplam = 0
    for rakam in okul_numarasi:
        toplam = toplam + int(rakam)
    return toplam


def parola_olustur(okul_numarasi):
    while True:
        parola = input("Parola belirleyiniz: ")
        if len(parola) < 8:
            print("Parola en az 8 karakter olmalıdır.")
            continue

        for karakter in parola:
            if karakter in rakamlar:
                break
        else:
            print("Parolada en az bir rakam olmalıdır.")
            continue

        dogru_cevap = dogrulama(okul_numarasi)
        cevap = input("Okul numaranızın rakamlarını toplayıp sonucu giriniz: ")
        if rakam_mi(cevap) == 1:
            if int(cevap) == dogru_cevap:
                print("Doğrulama başarılı.")
                return parola

        print("Doğrulama başarısız. Yeniden parola belirleyiniz.")


def pozitif_sayi_al(mesaj):
    while True:
        giris = input(mesaj)
        if rakam_mi(giris) == 1:
            sayi = int(giris)
            if sayi > 0:
                return sayi
        print("Pozitif bir tam sayı giriniz.")


print("Öğrenci Yazdırma Kotası Sistemi")
ad = isim_al("İsminiz: ")
soyad = isim_al("Soyisminiz: ")

while True:
    okul_numarasi = input("Okul numaranız: ")
    if rakam_mi(okul_numarasi) == 1:
        break
    print("Okul numarası boş olamaz ve yalnızca rakam içermelidir.")

parola = parola_olustur(okul_numarasi)

kota = 30
basarili_islem = 0
toplam_sayfa = 0
toplam_kagit = 0
program_acik = 1

while program_acik == 1:
    print("\nGiriş ekranı")
    kalan_hak = 4
    giris_basarili = 0
    while kalan_hak > 0:
        girilen_parola = input("Parolanız: ")
        if girilen_parola == parola:
            giris_basarili = 1
            print("Hoş geldiniz,", ad)
            break
        else:
            kalan_hak = kalan_hak - 1
            print("Yanlış parola. Kalan deneme hakkı:", kalan_hak)

    if giris_basarili == 0:
        print("Parola bloke oldu")
        parola = parola_olustur(okul_numarasi)
        continue

    while True:
        print("\n1. Kalan kotayı görüntüle")
        print("2. Belge yazdır")
        print("3. İşlem özetini görüntüle")
        print("4. Oturumu kapat")
        print("5. Programı sonlandır")
        secim = input("Seçiminiz: ")

        if secim == "1":
            print("Kalan kota:", kota)
        elif secim == "2":
            sayfa = pozitif_sayi_al("Belgenin sayfa sayısı: ")
            kopya = pozitif_sayi_al("Kopya sayısı: ")

            while True:
                tur = input("Yazdırma türü (T: tek taraflı, C: çift taraflı): ")
                if len(tur) != 1:
                    print("Yalnızca T veya C giriniz.")
                    continue
                if tur in "Tt":
                    bir_kopya_kagit = sayfa
                    break
                elif tur in "Cc":
                    # Tek kalan son sayfa da ayrı bir kâğıda basılır.
                    bir_kopya_kagit = (sayfa + 1) // 2
                    break
                else:
                    print("Yalnızca T veya C giriniz.")

            gereken_kagit = bir_kopya_kagit * kopya
            if gereken_kagit > kota:
                print("Yetersiz kota. Gereken kâğıt:", gereken_kagit)
                print("Kalan kota:", kota)
            else:
                kota = kota - gereken_kagit
                basarili_islem = basarili_islem + 1
                toplam_sayfa = toplam_sayfa + sayfa * kopya
                toplam_kagit = toplam_kagit + gereken_kagit
                print("Yazdırma tamamlandı. Kullanılan kâğıt:", gereken_kagit)
                print("Kalan kota:", kota)
        elif secim == "3":
            print("Başarılı yazdırma işlemi sayısı:", basarili_islem)
            print("Toplam yazdırılan sayfa sayısı:", toplam_sayfa)
            print("Toplam kullanılan kâğıt miktarı:", toplam_kagit)
            print("Kalan kota:", kota)
        elif secim == "4":
            print("Oturum kapatıldı.")
            break
        elif secim == "5":
            print("Program sonlandırıldı. Hoşça kalın!")
            program_acik = 0
            break
        else:
            print("Geçersiz seçim. 1 ile 5 arasında bir seçenek giriniz.")
