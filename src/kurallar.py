"""Konsol ödevindeki kuralların arayüzden bağımsız karşılığı."""

RAKAMLAR = "0123456789"
HARFLER = "abcçdefgğhıijklmnoöprsştuüvyzABCÇDEFGĞHIİJKLMNOÖPRSŞTUÜVYZ "
BASLANGIC_KOTA = 30
GIRIS_HAKKI = 4


def rakam_mi(metin):
    if not isinstance(metin, str) or metin == "":
        return False
    for karakter in metin:
        if karakter not in RAKAMLAR:
            return False
    return True


# Doğrulama kuralı: okul numarasındaki rakamların toplamı.
def dogrulama(okul_numarasi):
    toplam = 0
    for rakam in okul_numarasi:
        toplam = toplam + int(rakam)
    return toplam


def isim_gecerli(metin):
    return isinstance(metin, str) and bool(metin.strip()) and len(metin) <= 80 and all(
        harf in HARFLER for harf in metin
    )


def parola_gecerli(parola):
    return isinstance(parola, str) and 8 <= len(parola) <= 128 and any(
        karakter in RAKAMLAR for karakter in parola
    )


def kagit_hesapla(sayfa, kopya, tur):
    if type(sayfa) is not int or type(kopya) is not int:
        raise ValueError("Pozitif tam sayı giriniz.")
    if not 1 <= sayfa <= 100000 or not 1 <= kopya <= 100000:
        raise ValueError("Pozitif tam sayı giriniz.")
    if tur == "T":
        return sayfa * kopya
    elif tur == "C":
        return ((sayfa + 1) // 2) * kopya
    raise ValueError("Geçersiz yazdırma türü.")
