"""English / Turkish text for the app.

The agents and the grounding check work in English. For the Turkish UI,
tr() translates fixed strings by lookup and the agents' generated sentences
by pattern, so the facts and numbers stay exactly as the agents wrote them
(numbers keep their original format, e.g. $1.31M and 40.78%, to match the
evidence ledger).
"""
import re

LANGUAGES = {"en": "🇬🇧 English", "tr": "🇹🇷 Türkçe"}

TR = {
    # --- Page and form
    "A grounded due-diligence agent for Solana tokens": "Solana tokenleri için kanıta dayalı ön inceleme ajanı",
    "Seven agents collect, cross-check and challenge CoinGecko and Solana data, then write a memo in which every number is traced to its source.":
        "Yedi ajan CoinGecko ve Solana verilerini toplar, birbiriyle karşılaştırır ve sorgular; ardından her sayının kaynağını gösteren bir not yazar.",
    "SYSTEM READY": "SİSTEM HAZIR",
    "SOLANA MAINNET": "SOLANA ANA AĞ",
    "Token Investigation": "Token İncelemesi",
    "🆕 Newest Solana pool": "🆕 En yeni Solana havuzu",
    "Could not load new pools from CoinGecko.": "CoinGecko'dan yeni havuzlar yüklenemedi.",
    "Solana token mint address": "Solana token mint adresi",
    "Paste a token mint address, or pick an example above": "Bir token mint adresi yapıştırın ya da yukarıdan bir örnek seçin",
    "🚀 START INVESTIGATION": "🚀 İNCELEMEYİ BAŞLAT",
    "Enter a Solana token address first.": "Önce bir Solana token adresi girin.",
    "NEXUS agents are investigating...": "NEXUS ajanları inceliyor...",
    "Multi-Agent Orchestration": "Çoklu Ajan Düzeni",
    "A Manager agent runs seven specialists on every investigation.": "Her incelemede bir Yönetici ajan yedi uzman ajanı çalıştırır.",
    "Pick an example or paste a token mint address to start.": "Başlamak için bir örnek seçin ya da bir token mint adresi yapıştırın.",
    "on-chain checks via Solana RPC": "zincir üstü kontroller Solana RPC ile",
    "memo by Claude when configured": "not, ayarlıysa Claude tarafından",
    "Data provided by": "Veriler",
    "NEXUS is a research and due-diligence tool. Its risk signals are not investment advice and not a guarantee of safety.":
        "NEXUS bir araştırma ve ön inceleme aracıdır. Risk sinyalleri yatırım tavsiyesi değildir ve güvenlik garantisi vermez.",
    "Unknown token": "Bilinmeyen token",
    "READY": "HAZIR",
    "REPORTED": "RAPORLANDI",

    "Share this report": "Bu raporu paylaş",
    "tested on": "test:",
    "Investigate another token": "Başka bir token incele",
    "All": "Tümü",
    "New": "Yeni",
    "Trending": "Trend",
    "Latest scout run": "Tarayıcının son çalışması",
    "tokens": "token",
    "Loading the live scan; this is what the scout found on its last run.": "Canlı tarama yükleniyor; bu, tarayıcının son çalışmasında bulduğu sonuç.",
    "Positions above $50K are tested with a $50K sell and the result is applied to the whole position; selling all of a very large position at once would usually cost more.":
        "50 bin doları aşan pozisyonlar 50 bin dolarlık bir satışla test edilir ve sonuç pozisyonun tamamına uygulanır; çok büyük bir pozisyonu tek seferde satmak genellikle daha pahalıya gelir.",
    "Anyone with the link sees a fresh investigation of this token.": "Linki açan herkes bu tokenin güncel incelemesini görür.",
    # --- Track record
    "Track record": "İsabet kaydı",
    "did the radar get it right?": "radar doğru mu çıktı?",
    "The scout has saved what it said about {n} tokens since {since}. Each is checked again 24 hours after it was flagged; the first results appear here then.":
        "Tarayıcı {since} tarihinden beri {n} token hakkında ne dediğini kaydetti. Her token işaretlendikten 24 saat sonra yeniden kontrol edilir; ilk sonuçlar o zaman burada görünür.",
    "Flagged HIGH or CRITICAL": "YÜKSEK veya KRİTİK işaretlenen",
    "of those, collapsed within ~24 h": "bunlardan ~24 saatte çöken",
    "Scored LOW or ELEVATED": "DÜŞÜK veya ORTA puan alan",
    "Collapsed: price or liquidity down 90% or more, delisted, or no longer sellable.":
        "Çöktü: fiyat veya likidite %90 ya da daha fazla düştü, listeden çıktı ya da artık satılamıyor.",
    "{checked} tokens checked again about 24 hours after the scout flagged them, {waiting} still waiting. Tracking since {since}. Few tokens so far: read it as a sign, not a statistic.":
        "{checked} token, tarayıcı işaretledikten yaklaşık 24 saat sonra yeniden kontrol edildi; {waiting} token sırada. Takip başlangıcı: {since}. Henüz az token var: bunu istatistik değil, bir işaret olarak okuyun.",
    "Every follow-up": "Tüm takipler",
    "lost ≥50% or unsellable": "%50+ kayıp ya da satılamıyor",
    "HIGH/CRITICAL": "YÜKSEK/KRİTİK",
    "LOW/ELEVATED": "DÜŞÜK/ORTA",
    "Within about 24 hours: collapsed (price or liquidity down 90% or more, delisted or no longer sellable), fell 50% or more, or still had no sell route.":
        "Yaklaşık 24 saat içinde: çöktü (fiyat ya da likidite %90+ düştü, listeden çıktı ya da artık satılamıyor), %50+ düştü ya da hâlâ satış rotası yok.",
    "{c} collapsed, {f} fell 50%+, {s} still unsellable, {h} held; median price change of sellable tokens {m}":
        "{c} çöktü, {f} %50+ düştü, {s} hâlâ satılamıyor, {h} ayakta; satılabilenlerde medyan fiyat değişimi {m}",
    "STUCK": "SATILAMIYOR",
    "still no sell route": "hâlâ satış rotası yok",
    "Flagged": "İşaret",
    "Outcome": "Sonuç",
    "Price change": "Fiyat değişimi",
    "Why": "Neden",
    "Hours later": "Kaç saat sonra",
    "COLLAPSED": "ÇÖKTÜ",
    "FELL": "DÜŞTÜ",
    "HELD": "AYAKTA",
    "Prices and liquidity from CoinGecko, sell route from Jupiter, at scan time and again at follow-up. Raw data: docs/track/ in the repository.":
        "Fiyat ve likidite CoinGecko'dan, satış rotası Jupiter'den; tarama anında ve takipte ayrı ayrı alındı. Ham veri: depoda docs/track/.",
    "Every call is committed to the public repository by the scout bot, with a timestamp, before its follow-up:":
        "Her tahmin, takipten önce tarayıcı bot tarafından zaman damgasıyla herkese açık depoya kaydedilir:",
    "snapshot history": "kayıt geçmişi",
    "no longer listed on CoinGecko": "artık CoinGecko'da listelenmiyor",
    "could be sold, now has no sell route": "satılabiliyordu, artık satış rotası yok",
    "price down less than 50%": "fiyat %50'den az düştü",
    "no price change measured": "fiyat değişimi ölçülemedi",

    # --- Agents
    "Research Agent": "Araştırma Ajanı",
    "Liquidity Agent": "Likidite Ajanı",
    "Security Agent": "Güvenlik Ajanı",
    "Holder Agent": "Sahip Ajanı",
    "Skeptic Agent": "Şüpheci Ajan",
    "Auditor Agent": "Denetçi Ajan",
    "Memo Agent": "Not Ajanı",
    "Price, market cap and volume": "Fiyat, piyasa değeri ve hacim",
    "Pools by volume, reserve sanity": "Hacme göre havuzlar, rezerv kontrolü",
    "Authorities, Token-2022, honeypot": "Yetkiler, Token-2022, honeypot",
    "Concentration and holder count": "Yoğunlaşma ve sahip sayısı",
    "Cross-checks CoinGecko vs chain": "CoinGecko'yu zincirle karşılaştırır",
    "Evidence trail": "Kanıt izi",
    "Cited memo, numbers verified": "Kaynaklı not, sayılar doğrulanmış",

    # --- Memo
    "MEMO AGENT": "NOT AJANI",
    "LOW RISK SIGNALS": "DÜŞÜK RİSK SİNYALLERİ",
    "REVIEW REQUIRED": "İNCELEME GEREKLİ",
    "HIGH RISK": "YÜKSEK RİSK",
    "INSUFFICIENT DATA": "YETERSİZ VERİ",
    "Serious risk signals found; review the warnings before trading.": "Ciddi risk sinyalleri bulundu; işlem yapmadan önce uyarıları inceleyin.",
    "Some risk signals need a closer look.": "Bazı risk sinyalleri daha yakından incelenmeli.",
    "Not enough evidence yet to judge this token.": "Bu tokeni değerlendirmek için henüz yeterli kanıt yok.",
    "No risk signals found in the checked indicators.": "Kontrol edilen göstergelerde risk sinyali bulunamadı.",
    "Rule-based writer": "Kural tabanlı yazıcı",
    "Deterministic writer (no LLM)": "Deterministik yazıcı (LLM yok)",
    "Written by": "Yazan",
    "grounding check": "kanıt kontrolü",
    "points verified": "madde doğrulandı",
    "of": "/",
    "Claude was not used": "Claude kullanılmadı",
    "point(s) removed by the grounding check": "madde kanıt kontrolünde çıkarıldı",
    "What do E# and F# mean?": "E# ve F# ne anlama geliyor?",
    "E# ids point to the evidence ledger at the bottom of the page: each figure, the endpoint it came from and when. F# ids point to the Skeptic agent's findings. Before the memo is shown, every number in every point is checked against what that point cites; points that do not match are removed.":
        "E# kimlikleri sayfanın altındaki kanıt defterini gösterir: her rakam, geldiği uç nokta ve zamanı. F# kimlikleri Şüpheci ajanın bulgularını gösterir. Not gösterilmeden önce her maddedeki her sayı, o maddenin gösterdiği kaynakla karşılaştırılır; uymayan maddeler çıkarılır.",
    "warnings": "uyarı",
    "evidence_gaps": "kanıt eksiği",
    "cross_checks": "çapraz kontrol",
    "notes": "not",
    "cites no evidence": "kanıt göstermiyor",
    "Claude API key was rejected.": "Claude API anahtarı reddedildi.",
    "Claude API rate limit reached; try again shortly.": "Claude API istek sınırına ulaşıldı; biraz sonra tekrar deneyin.",
    "Could not reach the Claude API.": "Claude API'ye ulaşılamadı.",
    "Claude declined to write this memo.": "Claude bu notu yazmayı reddetti.",
    "Claude's memo was cut off.": "Claude'un notu yarıda kesildi.",
    "Claude returned a memo that is not valid JSON.": "Claude geçerli JSON olmayan bir not döndürdü.",

    # --- Sections and metrics
    "Market Overview": "Piyasa Özeti",
    "PRICE": "FİYAT",
    "MARKET CAP": "PİYASA DEĞERİ",
    "FDV": "TAM SEYRELTİLMİŞ DEĞER",
    "24H VOLUME": "24S HACİM",
    "Risk & Evidence": "Risk ve Kanıt",
    "Mint authority": "Mint yetkisi",
    "Freeze authority": "Dondurma yetkisi",
    "Mint authority:": "Mint yetkisi:",
    "Freeze authority:": "Dondurma yetkisi:",
    "Token program:": "Token programı:",
    "Extensions:": "Eklentiler:",
    "GeckoTerminal score:": "GeckoTerminal puanı:",
    "Honeypot (CoinGecko):": "Honeypot (CoinGecko):",
    "Active": "Aktif",
    "Revoked": "İptal edilmiş",
    "Unknown": "Bilinmiyor",
    "No assessment": "Değerlendirme yok",
    "No status": "Durum yok",
    "Warnings": "Uyarılar",
    "Evidence gaps": "Kanıt eksikleri",
    "Cross-checks passed": "Geçen çapraz kontroller",
    "Notes": "Notlar",
    "Nothing in this category.": "Bu kategoride bir şey yok.",
    "Holders": "Sahipler",
    "HOLDERS": "SAHİPLER",
    "TOP 10 SHARE": "İLK 10 PAYI",
    "LARGEST HOLDER": "EN BÜYÜK SAHİP",
    "DEVELOPER SHARE": "GELİŞTİRİCİ PAYI",
    "No data": "Veri yok",
    "On-chain holder check skipped: the public Solana RPC limits this call. Set SOLANA_RPC_URL to enable it.":
        "Zincir üstü sahip kontrolü atlandı: herkese açık Solana RPC bu çağrıyı sınırlıyor. Açmak için SOLANA_RPC_URL ayarlayın.",
    "Top holders (CoinGecko)": "En büyük sahipler (CoinGecko)",
    "Verified Liquidity": "Doğrulanmış Likidite",
    "VERIFIED POOLS": "DOĞRULANMIŞ HAVUZLAR",
    "CLEAN RESERVES": "TEMİZ REZERVLER",
    "RESERVES": "REZERVLER",
    "24H POOL VOLUME": "24S HAVUZ HACMİ",
    "LARGEST POOL SHARE": "EN BÜYÜK HAVUZ PAYI",
    "Flagged pool": "İşaretli havuz",
    "Pool": "Havuz",
    "Vol": "Hacim",
    "Address:": "Adres:",
    "24h volume:": "24s hacim:",
    "Reserve:": "Rezerv:",
    "Created:": "Oluşturulma:",
    "Contains this token:": "Bu tokeni içeriyor:",
    "Verified": "Doğrulandı",
    "Auditor & Evidence Ledger": "Denetçi ve Kanıt Defteri",
    "Sources:": "Kaynaklar:",
    "Checked at:": "Kontrol zamanı:",
    "Reports reviewed:": "İncelenen raporlar:",
    "Research": "Araştırma", "Liquidity": "Likidite", "Security": "Güvenlik",
    "Holder": "Sahip", "Skeptic": "Şüpheci",
    "rank": "sıra", "address": "adres", "label": "etiket", "share %": "pay %", "value": "değer",
    "figure": "rakam", "source": "kaynak", "recorded": "kayıt zamanı", "kind": "tür", "text": "metin",

    # --- Radar
    "📡 Radar": "📡 Radar",
    "🔎 Investigate": "🔎 İnceleme",
    "Radar": "Radar",
    "Refresh scan": "Taramayı yenile",
    "The scout screens the newest and trending Solana pools on its own, ranked by risk. Live CoinGecko and Solana data, refreshed every 5 minutes.":
        "Scout en yeni ve trend Solana havuzlarını kendi başına tarar ve riske göre sıralar. Canlı CoinGecko ve Solana verisi, 5 dakikada bir yenilenir.",
    "The scout is screening new and trending pools...": "Scout yeni ve trend havuzları tarıyor...",
    "TOKENS SCANNED": "TARANAN TOKEN",
    "MEMO POINTS VERIFIED": "DOĞRULANAN MADDE",
    "Risk": "Risk",
    "Source": "Kaynak",
    "All pools": "Tüm havuzlar",
    "New pools": "Yeni havuzlar",
    "Trending pools": "Trend havuzlar",
    "Screening queue": "Tarama listesi",
    "tokens, highest risk first": "token, en riskli önce",
    "Token": "Token",
    "Verdict": "Karar",
    "Liquidity": "Likidite",
    "24h vol": "24s hacim",
    "Age": "Yaş",
    "HIGH": "YÜKSEK", "REVIEW": "İNCELE", "NO DATA": "VERİ YOK", "LOW": "DÜŞÜK",
    "Tap a row to see its memo.": "Notunu görmek için bir satıra dokunun.",
    "Risk map": "Risk haritası",
    "liquidity vs trading activity": "likidite ve işlem hareketliliği",
    "Liquidity (USD, log)": "Likidite (USD, log)",
    "24h volume ÷ liquidity (log)": "24s hacim ÷ likidite (log)",
    "Bottom-left: thin liquidity and little trading, where most rugs sit. Colour is the memo verdict.":
        "Sol alt: sığ likidite ve az işlem; dolandırıcılıkların çoğu burada. Renk, notun kararını gösterir.",
    "Not enough liquidity data to plot.": "Çizmek için yeterli likidite verisi yok.",
    "Full investigation": "Tam inceleme",
    "pool": "havuz",
    # --- Exit test and risk score
    "Eight agents collect, cross-check and challenge CoinGecko, Solana and Jupiter data, test whether the token can be sold, then write a memo in which every number is traced to its source.":
        "Sekiz ajan CoinGecko, Solana ve Jupiter verilerini toplar, karşılaştırır ve sorgular; tokenin satılıp satılamayacağını test eder; ardından her sayının kaynağını gösteren bir not yazar.",
    "A Manager agent runs eight specialists on every investigation.": "Her incelemede bir Yönetici ajan sekiz uzman ajanı çalıştırır.",
    "Exit Agent": "Çıkış Ajanı",
    "Exit": "Çıkış",
    "Can you sell? Jupiter quotes": "Satabilir misin? Jupiter teklifleri",
    "Can you get out?": "Çıkabilir misin?",
    "SELLABLE": "SATILABİLİR",
    "HIGH EXIT COST": "ÇIKIŞ MALİYETİ YÜKSEK",
    "NO SELL ROUTE": "SATIŞ ROTASI YOK",
    "NOT TESTED": "TEST EDİLMEDİ",
    "Live Jupiter quotes for selling the token into a stablecoin, sized at the CoinGecko price. Loss = price impact, fees and any gap between the two prices.":
        "Tokeni stablecoin'e satmak için canlı Jupiter teklifleri; tutarlar CoinGecko fiyatına göre. Kayıp = fiyat etkisi, ücretler ve iki fiyat arasındaki fark.",
    "Exit test not run.": "Çıkış testi yapılmadı.",
    "NO ROUTE": "ROTA YOK",
    "returns": "getiri",
    "Sell": "Sat",
    "No routes found": "Rota bulunamadı",
    "RISK SCORE": "RİSK PUANI",
    "sum of the findings below": "aşağıdaki bulguların toplamı",
    "No warnings or evidence gaps added points.": "Puan ekleyen uyarı ya da kanıt eksiği yok.",
    "more": "tane daha",
    "ELEVATED": "ORTA",
    "CRITICAL": "KRİTİK",
    "Cannot be sold": "Satılamıyor",
    "Honeypot flag": "Honeypot işareti",
    "Exit trap": "Çıkış tuzağı",
    "Mint authority active": "Mint yetkisi aktif",
    "Freeze authority active": "Dondurma yetkisi aktif",
    "Data sources disagree": "Veri kaynakları uyuşmuyor",
    "Permanent delegate": "Kalıcı yetkili",
    "Transfer hook": "Transfer kancası",
    "Transfer fee": "Transfer ücreti",
    "Accounts start frozen": "Hesaplar dondurulmuş başlıyor",
    "Non-transferable": "Transfer edilemez",
    "Transfers can be paused": "Transferler durdurulabilir",
    "Thin liquidity": "Sığ likidite",
    "Costly exit": "Pahalı çıkış",
    "Single-holder concentration": "Tek sahip yoğunlaşması",
    "Top-10 concentration": "İlk 10 yoğunlaşması",
    "Developer holding": "Geliştirici payı",
    "Deep drawdown": "Derin düşüş",
    "Sharp pump": "Sert yükseliş",
    "Newly listed": "Yeni listelendi",
    "Unreliable pool": "Güvenilmez havuz",
    "Other warning": "Diğer uyarı",
    "Missing evidence": "Eksik kanıt",
    "Score": "Puan",
    "Sell $1k": "1k$ satış",
    "Risk score: sum of the Skeptic's findings, 0 to 100.": "Risk puanı: Şüpheci ajanın bulgularının toplamı, 0-100.",
    "Tap a row to see its memo. Sell $1k: value lost selling $1,000 on Jupiter right now.":
        "Notunu görmek için bir satıra dokunun. 1k$ satış: şu an Jupiter'da 1.000 $ satınca kaybedilen değer.",
    "SELLABLE UNDER 10% LOSS": "%10'DAN AZ KAYIPLA SATILABİLİR",
    "Price or decimals unknown, so the sell size cannot be set.": "Fiyat ya da ondalık bilinmiyor, satış tutarı belirlenemedi.",
    "Price unknown, so the sell size cannot be set.": "Fiyat bilinmiyor, satış tutarı belirlenemedi.",
    # --- Wallet
    "👛 Wallet": "👛 Cüzdan",
    "Wallet check": "Cüzdan kontrolü",
    "Paste any Solana wallet address. NEXUS reads its token balances from the chain and runs every agent on each holding, including a live test of selling the whole position. Read-only: nothing to connect or sign, nothing stored.":
        "Herhangi bir Solana cüzdan adresi yapıştırın. NEXUS token bakiyelerini zincirden okur ve her varlık için tüm ajanları çalıştırır; pozisyonun tamamını satma testini de canlı yapar. Sadece okuma: bağlanacak ya da imzalanacak bir şey yok, hiçbir şey saklanmaz.",
    "Solana wallet address": "Solana cüzdan adresi",
    "Paste a wallet address (not a token mint)": "Bir cüzdan adresi yapıştırın (token mint adresi değil)",
    "CHECK WALLET": "CÜZDANI KONTROL ET",
    "Tip: paste your own wallet to see which of your tokens carry the most risk and what you would get if you sold them now.":
        "İpucu: kendi cüzdanınızı yapıştırın; hangi tokenlerinizin en riskli olduğunu ve şimdi satsanız ne alacağınızı görün.",
    "Reading the wallet and checking each token...": "Cüzdan okunuyor ve her token kontrol ediliyor...",
    "The wallet could not be read.": "Cüzdan okunamadı.",
    "That does not look like a Solana wallet address.": "Bu bir Solana cüzdan adresine benzemiyor.",
    "No token balances found in this wallet.": "Bu cüzdanda token bakiyesi bulunamadı.",
    "WALLET VALUE (COINGECKO)": "CÜZDAN DEĞERİ (COINGECKO)",
    "IN HIGH-RISK TOKENS": "YÜKSEK RİSKLİ TOKENLERDE",
    "IF SOLD NOW (JUPITER)": "ŞİMDİ SATILSA (JUPITER)",
    "LOST TO EXIT": "ÇIKIŞTA KAYIP",
    "UNPRICED TOKENS": "FİYATSIZ TOKEN",
    "Wallet": "Cüzdan",
    "holdings checked": "varlık kontrol edildi",
    "smaller holdings not checked": "küçük varlık kontrol edilmedi",
    "dust balances under $1": "1 $ altı küçük bakiye",
    "Value": "Değer",
    "Sell all now": "Hepsini şimdi sat",
    "Sell all now: what selling the whole position on Jupiter would return right now, and the change against its CoinGecko value.":
        "Hepsini şimdi sat: pozisyonun tamamı şu an Jupiter'da satılsa ne getireceği ve CoinGecko değerine göre değişim.",
    "tokens without a CoinGecko price (possible spam airdrops)": "CoinGecko fiyatı olmayan token (olası spam airdrop)",
    "Tokens that arrive unasked and have no market price are a common lure: their names often point to fake claim sites that drain wallets. Do not visit links in their names and do not sign anything to claim or sell them.":
        "İstenmeden gelen ve piyasa fiyatı olmayan tokenler yaygın bir tuzaktır: adları çoğu zaman cüzdanı boşaltan sahte talep sitelerine yönlendirir. Adlarındaki bağlantılara girmeyin; talep etmek ya da satmak için hiçbir şey imzalamayın.",
    "Mint": "Mint",
    "Amount": "Miktar",
    # --- Statuses and fixed agent text
    "ANALYZED": "ANALİZ EDİLDİ",
    "INCOMPLETE": "EKSİK",
    "INCOMPLETE EVIDENCE": "EKSİK KANIT",
    "NO ISSUES FOUND IN CHECKED INDICATORS": "KONTROL EDİLEN GÖSTERGELERDE SORUN YOK",
    "ISSUER-CONTROLLED STABLECOIN": "İHRAÇÇI KONTROLLÜ STABLECOIN",
    "NO ACTIVE MINT/FREEZE AUTHORITY": "AKTİF MINT/DONDURMA YETKİSİ YOK",
    "These checks are not a full smart-contract security audit.": "Bu kontroller tam bir akıllı sözleşme güvenlik denetimi değildir.",
    "Finding no issue is not proof of safety.": "Sorun bulunmaması güvenli olduğunun kanıtı değildir.",
    "Every figure shown has an evidence id pointing to the endpoint it came from.": "Gösterilen her rakamın, geldiği uç noktayı gösteren bir kanıt kimliği vardır.",
    "Large holders include exchanges, pools and treasuries; concentration is a reason to look closer, not proof of risk.":
        "Büyük sahipler arasında borsalar, havuzlar ve hazineler de vardır; yoğunlaşma daha yakından bakmak için bir nedendir, riskin kanıtı değildir.",
    "Reserves are as reported by each pool; on their own they do not guarantee real trading depth or an executable price.":
        "Rezervler her havuzun bildirdiği değerlerdir; tek başlarına gerçek işlem derinliğini ya da gerçekleşebilir bir fiyatı garanti etmezler.",
    "No trading volume in the last 6 hours.": "Son 6 saatte işlem hacmi yok.",
    "Reserve reported but no 24h volume.": "Rezerv bildirilmiş ama 24 saatlik hacim yok.",
    "Solana mint authority data could not be read.": "Solana mint yetkisi verisi okunamadı.",
    "Solana mint authority data could not be verified.": "Solana mint yetkisi verisi doğrulanamadı.",
    "Mint authority is active: new tokens can be minted.": "Mint yetkisi aktif: yeni token basılabilir.",
    "Freeze authority is active: token accounts can be frozen.": "Dondurma yetkisi aktif: token hesapları dondurulabilir.",
    "Mint account does not look initialized.": "Mint hesabı başlatılmış görünmüyor.",
    "CoinGecko flags this token as a honeypot (buys may not be sellable).": "CoinGecko bu tokeni honeypot olarak işaretliyor (alınan tokenler satılamayabilir).",
    "Permanent delegate: an authority can transfer or burn tokens from any account.": "Kalıcı yetkili: bir yetkili herhangi bir hesaptan token transfer edebilir ya da yakabilir.",
    "Transfer fee: a fee is taken on every transfer.": "Transfer ücreti: her transferde ücret kesilir.",
    "Transfer hook: a program runs on every transfer and can block it.": "Transfer kancası: her transferde bir program çalışır ve transferi engelleyebilir.",
    "Default account state: new token accounts can start frozen.": "Varsayılan hesap durumu: yeni token hesapları dondurulmuş başlayabilir.",
    "Non-transferable: tokens cannot be moved after minting.": "Transfer edilemez: tokenler basıldıktan sonra taşınamaz.",
    "Pausable: transfers can be paused by an authority.": "Durdurulabilir: transferler bir yetkili tarafından durdurulabilir.",
    "Token price is not available.": "Token fiyatı mevcut değil.",
    "Market cap is not available.": "Piyasa değeri mevcut değil.",
    "No liquidity pool data found.": "Likidite havuzu verisi bulunamadı.",
    "No pool was verified to contain this token.": "Bu tokeni içerdiği doğrulanan havuz yok.",
    "Reserves of the matched pools could not be verified.": "Eşleşen havuzların rezervleri doğrulanamadı.",
    "Holder distribution is not available from CoinGecko yet.": "Sahip dağılımı henüz CoinGecko'da mevcut değil.",
    "Decimals differ between CoinGecko and the Solana mint account.": "Ondalık basamak sayısı CoinGecko ile Solana mint hesabı arasında farklı.",
    "Decimals match between CoinGecko and the Solana mint account.": "Ondalık basamak sayısı CoinGecko ile Solana mint hesabında aynı.",
    "CoinGecko API key is not set (COINGECKO_API_KEY).": "CoinGecko API anahtarı ayarlanmamış (COINGECKO_API_KEY).",
    "Mint account not found.": "Mint hesabı bulunamadı.",
    "Mint data could not be read.": "Mint verisi okunamadı.",
    "Token supply is zero or unavailable.": "Token arzı sıfır ya da mevcut değil.",

    # --- Evidence ledger labels and values
    "Price (USD)": "Fiyat (USD)",
    "Market cap (USD)": "Piyasa değeri (USD)",
    "Fully diluted valuation (USD)": "Tam seyreltilmiş değer (USD)",
    "24h token volume (USD)": "24s token hacmi (USD)",
    "Age of the oldest verified pool (days)": "Doğrulanmış en eski havuzun yaşı (gün)",
    "Verified pools (top 10 by 24h volume)": "Doğrulanmış havuzlar (24s hacme göre ilk 10)",
    "Reported reserves, verified pools (USD)": "Bildirilen rezervler, doğrulanmış havuzlar (USD)",
    "Reserves of unflagged pools (USD)": "İşaretsiz havuzların rezervleri (USD)",
    "24h volume, verified pools (USD)": "24s hacim, doğrulanmış havuzlar (USD)",
    "Largest unflagged pool share of reserves": "Rezervlerde en büyük işaretsiz havuzun payı",
    "Pools flagged as unreliable": "Güvenilmez olarak işaretlenen havuzlar",
    "Mint authority active (on-chain)": "Mint yetkisi aktif (zincir üstü)",
    "Freeze authority active (on-chain)": "Dondurma yetkisi aktif (zincir üstü)",
    "Token program (on-chain)": "Token programı (zincir üstü)",
    "Token-2022 extensions (on-chain)": "Token-2022 eklentileri (zincir üstü)",
    "Honeypot flag (CoinGecko)": "Honeypot işareti (CoinGecko)",
    "GeckoTerminal trust score (0-100)": "GeckoTerminal güven puanı (0-100)",
    "Holder count": "Sahip sayısı",
    "Top 10 holders' share of supply": "İlk 10 sahibin arz payı",
    "Largest single holder's share": "En büyük tek sahibin payı",
    "Developer wallet's share": "Geliştirici cüzdanının payı",
    "Top 10 token accounts' share (on-chain)": "İlk 10 token hesabının payı (zincir üstü)",
    "Days of daily price history": "Günlük fiyat geçmişi (gün)",
    "7-day price change": "7 günlük fiyat değişimi",
    "30-day price change": "30 günlük fiyat değişimi",
    "Drop from the 30-day high": "30 günlük zirveye göre değişim",
    "Price history is not available.": "Fiyat geçmişi mevcut değil.",
    "Market cap is not above FDV, as expected.": "Piyasa değeri beklendiği gibi FDV'nin üzerinde değil.",
    "Price history": "Fiyat geçmişi",
    "7D CHANGE": "7G DEĞİŞİM",
    "30D CHANGE": "30G DEĞİŞİM",
    "FROM 30D HIGH": "30G ZİRVEYE GÖRE",
    "DAYS OF HISTORY": "GEÇMİŞ (GÜN)",
    "Daily close in the main verified pool (CoinGecko OHLCV).": "Ana doğrulanmış havuzdaki günlük kapanış (CoinGecko OHLCV).",
    "yes": "evet", "no": "hayır", "unknown": "bilinmiyor", "none": "yok",
}

_AUTH = {"Mint authority": "Mint yetkisi", "Freeze authority": "Dondurma yetkisi"}
_STATE = {"active": "aktif", "revoked": "iptal edilmiş"}


def _age(text):
    text = text.strip()
    if text == "under a minute":
        return "bir dakikadan az"
    match = re.fullmatch(r"([\d.]+) hours?", text)
    if match:
        return f"{match.group(1)} saat"
    match = re.fullmatch(r"(\d+) minutes?", text)
    return f"{match.group(1)} dakika" if match else text


def _list(text, sep):
    return sep.join(tr(part.strip().rstrip(".") + ".").rstrip(".") for part in text.split(sep))


PATTERNS = [
    (r"price ([+-]\d+)%", lambda m: f"fiyat %{m[1]}"),
    (r"liquidity ([+-]\d+)%", lambda m: f"likidite %{m[1]}"),
    (r"Pool (.+?) \((\S+)\) flagged: (.+?)(?: It holds ([\d.]+%) of verified reserves, so it is not counted as a warning\.)?",
     lambda m: f"{m[1]} ({m[2]}) havuzu işaretlendi: {tr(m[3])}"
               + (f" Doğrulanmış rezervlerdeki payı {m[4]} olduğu için uyarı sayılmadı." if m[4] else "")),
    (r"Reported reserve is (\S+)x the 24h volume; the reserve figure may be unreliable\.",
     lambda m: f"Bildirilen rezerv 24 saatlik hacmin {m[1]} katı; rezerv rakamı güvenilmez olabilir."),
    (r"Thin liquidity: unflagged pools hold (\S+) in reserves \(below (\S+)\); a modest sell can move the price sharply\.",
     lambda m: f"Sığ likidite: işaretsiz havuzlarda {m[1]} rezerv var ({m[2]} altında); küçük bir satış fiyatı sert oynatabilir."),
    (r"Newly listed: the oldest verified pool is (.+) old\.",
     lambda m: f"Yeni listelendi: doğrulanmış en eski havuz {_age(m[1])} önce açıldı."),
    (r"Reserve data reviewed for (\d+) matched pools?\.",
     lambda m: f"{m[1]} eşleşen havuzun rezerv verisi incelendi."),
    (r"No pool was verified to contain this token \((\d+) pools could not be verified\)\.",
     lambda m: f"Bu tokeni içerdiği doğrulanan havuz yok ({m[1]} havuz doğrulanamadı)."),
    (r"(Mint authority|Freeze authority): CoinGecko and the chain agree \((active|revoked)\)\.",
     lambda m: f"{_AUTH[m[1]]}: CoinGecko ve zincir aynı bilgiyi veriyor ({_STATE[m[2]]})."),
    (r"(Mint authority|Freeze authority): CoinGecko reports '(.+)' but the chain shows (active|revoked)\. The chain is authoritative\.",
     lambda m: f"{_AUTH[m[1]]}: CoinGecko '{m[2]}' diyor ama zincir {_STATE[m[3]]} gösteriyor. Esas alınan zincirdir."),
    (r"(Mint authority|Freeze authority) is active\.", lambda m: f"{_AUTH[m[1]]} aktif."),
    (r"Total supply matches the chain within (\S+)\.", lambda m: f"Toplam arz zincirle uyuşuyor (fark {m[1]})."),
    (r"Total supply differs from the chain by (\S+)\.", lambda m: f"Toplam arz zincirden {m[1]} farklı."),
    (r"Top 10 share: CoinGecko (\S+) \(owners\) vs chain (\S+) \(token accounts, pool vaults included\)\.",
     lambda m: f"İlk 10 payı: CoinGecko {m[1]} (sahipler), zincir {m[2]} (token hesapları, havuz kasaları dahil)."),
    (r"Top 10 holders own (\S+) of supply \(above (\S+)\)\.",
     lambda m: f"İlk 10 sahip arzın {m[1]} kadarını tutuyor ({m[2]} üzerinde)."),
    (r"One holder owns (\S+) of supply \(above (\S+)\)\.",
     lambda m: f"Tek bir sahip arzın {m[1]} kadarını tutuyor ({m[2]} üzerinde)."),
    (r"Developer wallet holds (\S+) of supply\.", lambda m: f"Geliştirici cüzdanı arzın {m[1]} kadarını tutuyor."),
    (r"(.+) active; expected for (\S+) \(controlled by (.+)\)\.",
     lambda m: f"{' ve '.join(_AUTH.get(p, p) for p in m[1].split(' and ')).replace(' ve Dondurma', ' ve dondurma')} aktif; "
               f"{m[2]} için beklenen bir durum ({m[3]} kontrolünde)."),
    (r"Issuer-controlled by (.+)\.", lambda m: f"İhraççı {m[1]} tarafından kontrol ediliyor."),
    (r"(\S+) is a known stablecoin issued by (.+) \(matched by exact mint address\)\. Active mint and freeze "
     r"authority is expected here: the issuer mints and burns supply and can freeze accounts for legal orders\.",
     lambda m: f"{m[1]}, {m[2]} tarafından çıkarılan bilinen bir stablecoin (tam mint adresiyle eşleşti). "
               "Burada aktif mint ve dondurma yetkisi beklenen bir durum: ihraççı arzı basar ve yakar, "
               "yasal kararlar için hesapları dondurabilir."),
    (r"Inconsistent data: market cap \((\S+)\) is larger than FDV \((\S+)\)\. Market cap likely counts supply on "
     r"other chains or is stale; do not compare it with Solana-only figures\.",
     lambda m: f"Tutarsız veri: piyasa değeri ({m[1]}) FDV'den ({m[2]}) büyük. Piyasa değeri büyük olasılıkla "
               "başka zincirlerdeki arzı da sayıyor ya da güncel değil; yalnızca Solana'ya ait rakamlarla karşılaştırmayın."),
    (r"Token price agrees with the latest daily close in its main pool \(gap (\S+)\)\.",
     lambda m: f"Token fiyatı ana havuzdaki son günlük kapanışla uyuşuyor (fark {m[1]})."),
    (r"Token price differs from the latest daily close in its main pool by (\S+)\.",
     lambda m: f"Token fiyatı ana havuzdaki son günlük kapanıştan {m[1]} farklı."),
    (r"Price is (\S+) below its 30-day high\.", lambda m: f"Fiyat 30 günlük zirvesinin {m[1]} altında."),
    (r"Price rose (\S+) in 7 days; moves this sharp often reverse\.",
     lambda m: f"Fiyat 7 günde {m[1]} yükseldi; bu kadar sert hareketler çoğu zaman geri döner."),
    (r"Price moved (\S+) over 7 days(?: and (\S+) over 30 days)?\.(?: Change from the 30-day high: (\S+)\.)?",
     lambda m: f"Fiyat 7 günde {m[1]}" + (f", 30 günde {m[2]}" if m[2] else "") + " değişti."
               + (f" 30 günlük zirveye göre değişim: {m[3]}." if m[3] else "")),
    (r"Sell (\$[\d,]+): USD received", lambda m: f"{m[1]} satışı: alınan USD"),
    (r"Sell (\$[\d,]+): value lost", lambda m: f"{m[1]} satışı: kayıp"),
    (r"Sell (\$[\d,]+): Jupiter route found", lambda m: f"{m[1]} satışı: Jupiter rotası bulundu"),
    (r"No sell route: Jupiter found no way to sell even (\S+) of this token for a stablecoin, so it may not be sellable\.",
     lambda m: f"Satış rotası yok: Jupiter bu tokenin {m[1]} tutarını bile stablecoin'e satmanın yolunu bulamadı; satılamıyor olabilir."),
    (r"Exit trap risk: Jupiter found no route to sell (\S+) of this token for a stablecoin\.",
     lambda m: f"Çıkış tuzağı riski: Jupiter bu tokenin {m[1]} tutarını stablecoin'e satacak rota bulamadı."),
    (r"Exit trap risk: selling (\S+) on Jupiter returns (\S+) \((\S+) lost to price impact and fees\)\.",
     lambda m: f"Çıkış tuzağı riski: Jupiter'da {m[1]} satış {m[2]} getiriyor (fiyat etkisi ve ücretlerle {m[3]} kayıp)."),
    (r"Costly exit: selling (\S+) on Jupiter returns (\S+) \((\S+) lost to price impact and fees\)\.",
     lambda m: f"Pahalı çıkış: Jupiter'da {m[1]} satış {m[2]} getiriyor (fiyat etkisi ve ücretlerle {m[3]} kayıp)."),
    (r"Jupiter pays (\S+) more than the CoinGecko price for a (\S+) sell; one of the two prices is stale\.",
     lambda m: f"Jupiter {m[2]} satış için CoinGecko fiyatından {m[1]} fazla ödüyor; iki fiyattan biri güncel değil."),
    (r"A (\S+) sell routes on Jupiter and returns (\S+) \((\S+) lost\), in line with the CoinGecko price\.",
     lambda m: f"{m[1]} satış Jupiter'da rota buluyor ve {m[2]} getiriyor ({m[3]} kayıp); CoinGecko fiyatıyla uyumlu."),
    (r"A (\S+) sell routes on Jupiter and returns (\S+) \((\S+) above the CoinGecko price\), in line with the CoinGecko price\.",
     lambda m: f"{m[1]} satış Jupiter'da rota buluyor ve {m[2]} getiriyor (CoinGecko fiyatının {m[3]} üzerinde)."),
    (r"Selling (\S+) on Jupiter returns (\S+) \((\S+) above the CoinGecko price\)\.",
     lambda m: f"Jupiter'da {m[1]} satış {m[2]} getiriyor (CoinGecko fiyatının {m[3]} üzerinde)."),
    (r"Selling (\S+) on Jupiter returns (\S+) \((\S+) lost\)\.",
     lambda m: f"Jupiter'da {m[1]} satış {m[2]} getiriyor ({m[3]} kayıp)."),
    (r"Exit test could not run: (.+)", lambda m: f"Çıkış testi yapılamadı: {tr(m[1])}"),
    (r"Jupiter could not be reached \((\w+)\)\.", lambda m: f"Jupiter'a ulaşılamadı ({m[1]})."),
    (r"The token (\S+) is not tradable", lambda m: f"{m[1]} tokeni işlem görmüyor"),
    (r"Jupiter returned HTTP (\d+)\.", lambda m: f"Jupiter HTTP {m[1]} döndürdü."),
    # Rule-based memo points
    (r"Trades at (\S+) with (\S+) of 24h volume\.",
     lambda m: f"{m[1]} fiyatından işlem görüyor; 24 saatlik hacim {m[2]}."),
    (r"(\d+) verified pools? reports? (\S+) in reserves\.",
     lambda m: f"{m[1]} doğrulanmış havuz toplam {m[2]} rezerv bildiriyor."),
    (r"The top 10 holders own (\S+) of supply\.", lambda m: f"İlk 10 sahip arzın {m[1]} kadarını tutuyor."),
    (r"Cross-checks between CoinGecko and the Solana chain(?: passed)?: (.+)\.",
     lambda m: f"CoinGecko ile Solana zinciri karşılaştırmaları: {_list(m[1], '; ')}."),
    # Grounding check problems and errors
    (r"cites unknown ids (.+)", lambda m: f"bilinmeyen kimlikler gösteriyor: {m[1]}"),
    (r"'(.+)' does not match the cited evidence", lambda m: f"'{m[1]}' gösterilen kanıtla uyuşmuyor"),
    (r"CoinGecko API returned HTTP (\d+)", lambda m: f"CoinGecko API HTTP {m[1]} döndürdü"),
    (r"Claude API error (\d+)\.", lambda m: f"Claude API hatası {m[1]}."),
]
PATTERNS = [(re.compile(pattern, re.S), build) for pattern, build in PATTERNS]


def tr(text):
    """Turkish for an English string; unknown text is returned unchanged."""
    if not isinstance(text, str) or not text:
        return text
    if text in TR:
        return TR[text]
    for pattern, build in PATTERNS:
        match = pattern.fullmatch(text)
        if match:
            return build(match)
    # Several sentences: translate each one that is known.
    parts = re.split(r"(?<=\.) (?=[A-Z])", text)
    if len(parts) > 1:
        return " ".join(tr(part) for part in parts)
    return text


def translator(lang):
    """Return t(text) for the chosen language."""
    if lang == "tr":
        return tr
    return lambda text: text
