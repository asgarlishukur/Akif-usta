# Daimi istehsal standartı — APPROVED (istifadəçinin tapşırığı, 2026-12-29, D-81)

İstifadəçinin birinci seriyanın sonuna qədər verdiyi bütün kommentlərin, düzəlişlərin və təsdiqlərin bir siyahısı. **Bütün gələcək seriyalara** aiddir.
Hər ssenaridən, səs yazısından, video sorğusundan və montajdan əvvəl oxunur. Təfərrüat göstərilən fayllardadır; ziddiyyət olsa, istifadəçinin son sözü üstündür.
Mənbəyi "dərs" olan bəndlər istifadəçinin sözü yox, birinci seriyadan çıxan texniki nəticədir.

Yoxlanan forması: `../memory/quality.yaml` (meyarlar) və `../memory/problems.yaml` (keçmiş səhvlər). Burada yazılan qaydanı sistem orada tətbiq edir (D-86).

## 1. İş qaydası
- Kadr spesifikasiyası və davamlılıq protokolu (istifadəçi, 2026-12-29, D-87): ilk kreditdən əvvəl hər klipin texniki kartı olur (səhnənin vəziyyəti, kamera, saniyəlik hərəkətlər, dialoq, fizika, qonşu klip) və bütün kartlar bir-biri ilə yoxlanır. Kamera dəyişəndə məkan dəyişmir. Məkanın sxemi: `../memory/places.yaml`.
- İstifadəçi ssenariyə və yaradıcılığa baxır, texniki istehsal və keyfiyyət sistemin məsuliyyətidir (istifadəçi, 2026-12-29).
- İstifadəçi rejissor, montajçı və keyfiyyət nəzarətçisi deyil: səhvi sistem özü tapır, səbəbini yazır və təkrar etmir (istifadəçi, 2026-12-29). Bir seriyaya 200-dən çox kredit qəbuledilməzdir.
- Əvvəl pulsuz montaj və səs düzəlişi, sonra bir klipin təkrarı. Bir klip kifayətdirsə, bütün video yenidən yaradılmır. Təsdiqlənmiş kadrlar maksimum işlədilir.
- Yeni klip köhnəsi ilə yan-yana müqayisə edilir. Açıq daha yaxşı deyilsə, köhnəsi qalır.
- İstifadəçi yalnız **ssenarini** və **hazır videonu** təsdiqləyir. Aralıq kliplər, xırda təsdiqlər və lazımsız sınaqlar yoxdur (D-78).
- Ssenari təsdiqlənmədən generasiya başlamır və kredit xərclənmir.
- Hər seriyanın kredit limiti ayrıca təsdiqlənir. 55/71 limiti 48 saniyəlik format üçün idi; 90 saniyəlik seriyanın limitini istifadəçi hələ təsdiqləməyib, smeta təxminən 95, təkrarlarla 125-ə qədərdir (D-84). Aşmaq üçün ayrıca təsdiq alınır. Limit seriyadan seriyaya özü keçmir.
- Yalnız alınmayan klip təkrarlanır: klip başına ən çox bir dəfə, sorğu dəyişdirilərək, limit daxilində. Yaxşı kliplər saxlanılır.
- İstehsal yalnız büdcə limiti və ya kritik problem olanda dayanır. Kredit qənaətinə görə keyfiyyət qurban verilmir.
- Aylıq 300 AZN limitinə bütün xidmətlər daxildir. Hər ödənişli addımdan sonra xərc və qalıq yazılır.
- Xırda vizual qüsura görə lazımsız təkrar generasiya edilmir (istifadəçi, 2027-01-02, D-93): pulsuz düzəlir və ya olduğu kimi qalır və istifadəçiyə yazılır.
- Mövcud zəncirdən istifadə olunur (`python -m akif.episode`), yenidən qurulmur. Referans, açar və məlumat istifadəçidən ikinci dəfə istənmir.
- YouTube-da avtomatik yayım yoxdur.

## 2. Personajlar (`characters.md`, `../references.yaml`)
- Üz, bədən, geyim yalnız təsdiqlənmiş MASTER referanslardandır. Generasiya olunmuş və ya rədd edilmiş kliplərin kadrları referans olmur.
- **Akif:** yeganə düzgün üz MASTER şəklin yuxarı-sol pozasıdır. Şirin, isti, bic təbəssümlü. Şişmiş, yorğun, qızarmış, yaşlı və ya qaşqabaqlı üz yoxdur. Eynək, qələm, saat yoxdur; boynunda nazik köhnə pambıq dəsmal var, şərf deyil. Adi, ciddi "usta" obrazına çevrilmir.
- **Akifin komediyası (istifadəçi, 2027-01-02, D-93):** zarafatı ciddi sifətlə deyir, gülməli olan da budur. Gülüş və təbəssüm yalnız emosional olaraq uyğun məqamda olur, kartda saniyəsi ilə yazılır. Gözləri isti qalır, qaşqabaq yoxdur.
- MASTER üz hər klipin əvvəlində, ortasında və sonunda ayrıca yoxlanılır (istifadəçi, 2027-01-02, D-93).
- **Seymur:** 179 sm, çox arıq, buruq saç, böyük qulaqlar. Yağ ləkəsi **yalnız sol yanağında, bir dənə**; burnunda və ya başqa yerdə əlavə ləkə olmur (birinci seriyada təkrarlanan qüsur). Futbolka təmiz ağdır.
- **Şupçelnik:** nadir görünür, hər seriyada məcburi deyil. Görünəndə təbii pişikdir, danışmır, süni miyoldama yoxdur.
- Başlar referansdakı kimidir, bədən normal yetkin bədəndir. Üz danışanda və dönəndə dəyişmir.
- Müvəqqəti personajın üzü, geyimi və səsi seriya boyu eynidir; başqa seriyaya səbəbsiz keçmir.

## 3. Məkan və görüntü (`locations.md`, `style.md`)
- Qaraj, həyət və çay küncü yalnız təsdiqlənmiş referanslardandır. Bir otağın bir versiyası olur.
- Fondakı avtomobillər müxtəlif marka, model və rəngdədir, eyni maşın süni şəkildə təkrarlanmır (istifadəçi, 2027-01-02, D-93).
- Neytral, bir az soyuq gün işığı; canlı, təbii rənglər. Narıncı/sepiya, solğun "qocamoca" ton yoxdur.
- Fon dolu, yaşanmış, bulanıq və bir az canlıdır; boş və ya rəsm kimi deyil. Plastik dəri, yazı, loqo, su nişanı yoxdur.
- İşıq, maşın, rekvizit və yerlər kadrdan kadra uyğundur. Sonra lazım olan hər şey ilk kadrdan görünür.

## 4. Ssenari (Creative Direction, Screenwriter Knowledge)
**Yeni strategiya (istifadəçi, 2027-01-01, D-92). Aşağıdakı köhnə bəndlərlə ziddiyyət olanda bu üstündür:**
- Yeni seriya təxminən **120-180 saniyədir**, hekayə tələb edərsə daha uzun. 16:9, tammetrajlı YouTube epizodu, Shorts deyil. Dialoq, emosiya, reaksiya və keçid müddət xatirinə kəsilmir.
- Serial avtomobillər ətrafında Bakı məhəllə həyatıdır: küçə, qonşu ustalar, çayxana, Stalova, bazar, ailə, dostluq, pul, borc, Akifin motosikleti, Seymurun şəxsi həyatı. Hadisələr yalnız sexdə baş vermir.
- Akif bic və fürsətcildir, xırda, yaradıcı fırıldaqlar qurur, bəzən öz oyununun qurbanı olur, amma sevilən insandır. Nə mənfi, nə ideal. Seymur eyni tip zarafatın mənbəyi deyil. Şupçelnik məcburi deyil.
- Hook hekayənin içində yenidən qarşıya çıxır. Əsas hekayə həmin seriyada bitir, yan xətt davam edə bilər. Hər final kövrək olmur.
- Çətin səhnə əvvəlcədən müəyyən edilir, lazım olsa ona proporsiya və kompozisiya referansı hazırlanır. Akif və Seymurun boy fərqi, maşın, mebel və alətlərin ölçüsü hər kadrda düzgündür.

**Əvvəlki 90 saniyəlik standart** (təsdiqlənmiş 90 saniyəlik ssenarilər üçün qalır):
- Seriya **90 saniyədir** (D-84): **84 saniyə hekayə** + hazır **6 saniyəlik** outro faylı. Outro kəsilmir və yenidən yaradılmır.
- Məqsəd 90 saniyəyə daha çox söz yerləşdirmək deyil, 90 saniyəlik maraqlı komediya yaşatmaqdır. Hekayə süni dialoqla və lazımsız səhnə ilə uzadılmır; hadisə inkişaf edir, situasiyalar və gözlənilməz dönüşlər artır.
- Mimikaya, baxışa, reaksiyaya və təbii pauzaya ayrıca vaxt verilir. Hər saniyədə danışıq olmur: bəzən Akifin baxışı replikadan gülməlidir. Dialoq tələsik oxunmur. Bələdçi: seriyada təxminən 60-105 söz.
- Əsas avtomobil zarafatı ilə yanaşı hər seriyada **2-3 kiçik situasiya komediyası** olur.
- Tövsiyə olunan quruluş (sərt şablon deyil, hekayənin axarı üstündür): 0-5 hook · 5-20 başlanğıc · 20-40 problemin inkişafı · 40-60 komik situasiyalar və dönüş · 60-80 kulminasiya · 80-84 final zarafatı · 84-90 outro. Final gözlənilməz, güclü və yaddaqalandır.
- Açılış hadisənin ən vurucu anıdır, sonra əvvələ qayıdılır və həmin səhnəyə təbii çatılır. İkinci dəfə səhnə yeni məlumatla davam edir. Hook final zarafatını açmır. Hook üçün ayrıca klip yaradılmır.
- Əvvələ keçid hər seriyada başqadır. Hər 10-15 saniyədə yeni nəsə olur. Salamlaşma, uzun giriş, boş replika yoxdur.
- Seriya müstəqil baxılır, mövzusu maşındır, hadisə həmin seriyada bitir, məntiqi möhkəmdir. Mem başlanğıcdır, zarafat deyil.
- **Akif** pulgir göstərilmir: hər seriyada başqa xasiyyəti açılır, tamaşaçı onu sevməlidir. **Seymur** müstəqil komik personajdır, sadəlövhdür, axmaq deyil; bəzən ən güclü zarafat və ya hadisənin səbəbi odur.
- Zarafat izah olunmur. Güclü zarafatdan sonra zəif replika yoxdur. Süni duyğu (göz yaşı) yoxdur.
- Ən azı 3 hook və 3 final variantı düşünülür. Məqsəd: "bunu filankəsə göndərim" reaksiyası.
- Trend iddiası yalnız yoxlanılıbsa yazılır.

## 5. Dil və tələffüz
- Təmiz Azərbaycan dili, təbii Bakı danışığı: "gələcəm", "gələcəyəm" yox. **Türkcə söz, şəkilçi və ya tələffüz qətiyyən yoxdur.**
- Lüğət: "dalni" (yumşaq rus "l"-i), "arjinal", "BMW" = "be-em-ve". Yeni düzəliş bura və `audio.md`-yə yazılır.
- Avtomatik dil tanıma sübut deyil. Tələffüz haqqında son söz istifadəçinindir.

## 6. Səs və aktyorluq (`audio.md`)
- Akif və Seymurun təsdiqlənmiş səsləri dəyişmir. Qalanlar üçün yalnız Azərbaycan səsləri; bir seriyada hər kəsin səsi fərqlidir.
- Mətn oxunmur, **yaşanır**: nəfəs, duruxma, pauza, zarafat ritmi. Temp canlı və axıcıdır. Diktor, teatr və robot tonu yoxdur.
- Səs göstərişi bir-iki sözlük olur (dərs: uzun göstəriş nitqi yavaşladır və türk tələffüzünə çəkir).
- Gülüş və ah replika ilə bir yerdə yazılır, sonradan yapışdırılmır; gülüş bir az alçaq olur.
- Videoda danışanda bədən də oynayır: iş görür, əşyaya toxunur, həmsöhbətə baxır. Danışmayanlar da canlıdır, amma ağızları tərpənmir. Hərəkət şişirdilmir.
- Prompt qısadır: vəziyyət və istək yazılır, saniyə-saniyə mimika yox. (Texniki kart hərəkətləri və reaksiyaları saniyə üzrə planlaşdırır, D-87; orada da qaş və göz əzələsi yox, nə baş verdiyi və nə hiss edildiyi yazılır.)

- Replikalar ayrılmış saniyəyə **təbii** sığır. Danışıq süni sürətləndirilmir: sığmırsa, söz və ya kadr dəyişir. (Akifin təsdiqlənmiş səsinin öz tempi GOLDEN VOICE-dəki kimi qalır, ondan artıq sürət verilmir.)

## 7. Kamera (`style.md`, D-70, D-89)
- Kamera hərəkəti məcburi deyil: zarafat üzdə, pauzada və ya tablodadırsa, kamera sabit qalır. Hərəkət edirsə, fiziki, səbəbli və insan addımı sürətindədir; ön və arxa plan bir-birinə görə yerini dəyişir.
- Bir klip = bir fasiləsiz plan; plan dəyişikliyi montajda edilir.
- Danışanın üzü kameraya baxır. Vacib reaksiya montajda qalan saniyələrin içindədir.
- Hər personaj və əşya bir ID ilə klipdən-klipə izlənir; maşının sağı-solu sürücüyə görə yazılır, ekrana görə yox.
- "Canlandırılmış şəkil" də, uçan, fırlanan və ya sürətli kamera da yoxdur. Kəskin zoom yoxdur, yaxınlaşma rəvandır.
- Kamera təbii və müxtəlifdir: sabit kadr, yavaş yaxınlaşma, yandan izləmə və fokus keçidi bölüm boyu balanslaşdırılır, eyni hərəkət ardıcıl təkrarlanmır (istifadəçi, 2027-01-02, D-93).
- Rəqəmsal yaxınlaşdırma kamera hərəkəti sayılmır: kamera fiziki yerini dəyişir, perspektiv, fon parallaksı və fokus təbiidir, adamlar kadrın əvvəlində artıq hərəkətdədir. Komik sükut və emosional anda sabit kamera olar (istifadəçi, 2027-01-02, D-94).
- Kamera bucağı dəyişəndə personajların boyu, baş-bədən nisbəti və maşına nisbəti dəyişmir, heç kim səbəbsiz yer dəyişmir, 180 dərəcə qaydası pozulmur, söhbət edənlər süni düzülmür (D-94).
- Yan personajlar da canlı oynayır: bədən çəkisi, əllər, mimika; dialoq oxuyan maneken yoxdur. Gülüş qısa və təbiidir (D-94).
- **Alver və dialoq canlı ünsiyyətdir** (istifadəçi, 2027-01-02, D-95): danışan qarşısındakının üzünə baxır, onun reaksiyasını görür və növbəti sözünü ona uyğun deyir. Həmsöhbət kadrda görünür (çiyin üstündən plan və ya qısa cavab kadrı). Bir replikada bir kiçik əl hərəkəti olur; qaş daimi qalxmış, qol havada asılı qalmır.
- **Ayrılma tam göstərilir** (D-95): əvvəl söz («Nəysə, biz getdik»), sonra dönmə və ilk addımlar eyni kadrda, yalnız bundan sonra arxadan gələn səs. Heç kim kəsimdən sonra birdən-birə uzaqda görünmür.
- **Gəliş tam göstərilir** (D-95): nəqliyyat küçədən dönür, yavaşıyır, darvazadan keçir, dayanır, adamlar axıra qədər düşür. Motorun səsi kəsimlərdə qırılmır və yalnız mühərrik sönəndə bitir. Arxa planda da motosiklet, qoşqu, adamlar, darvaza və maşınlar pulsuz 3D maketdəki bir miqyasdadır; qoşqunun eni, təkərlərin fırlanması və yana yatması ayrıca yoxlanılır.
- **Kəsimdə sıçrayış yoxdur** (D-95): hər birləşmədə hər adamın yeri, duruşu, baxışı və əlindəki əşya əvvəlki kadrın son anı ilə tutuşdurulur.
- Ümumi, orta və yaxın planlar mənalı keçidlə növbələşir. Akifin olduğu hər səhnədə aydın yaxın planı var.
- Replikada deyilən və ya zarafatı daşıyan hərəkət replikadan **əvvəl 1-2 saniyə aydın görünür**; lazım olsa, ona ayrıca kadr verilir.

## 8. Generasiya
- Yalnız **Muse Video 2.0**, 720p, 16:9 (D-74). Model istifadəçinin ayrıca icazəsi olmadan dəyişmir. Wan 2.7 yoxdur, süni kadr interpolasiyası yoxdur, təsdiqlənmiş açılış kadrına toxunulmur.
- Bir klipdə bir danışan əsas qaydadır. Bir neçə danışan lazımdırsa, bu, ssenari ilə birlikdə istifadəçiyə yazılır və icazə alınır.
- Eyni səhnənin əvvəlki klipi video referans kimi verilmir.
- Bir neçə nəfər danışanda hər kəs öz kadrında, növbə ilə danışır; replikalar üst-üstə düşmür, səslər və dodaqlar qarışmır.
- Seriyanın maşınının modeli, rəngi, diskləri və detalları, müvəqqəti personajların üzü və geyimi bütün səhnələrdə eynidir: hər biri üçün bir referans hazırlanır və hər klipə o əlavə olunur.
- Əşyaların fizikası təbiidir: çəki, sürtünmə, tarazlıq. Heç nə uçmur, sürüşmür, öz-özünə yox olmur. Kapotun üstündəki əşya kapotun eyni nöqtəsində qalır və yalnız onunla birlikdə qalxır (istifadəçi, "Kirvə").
- **Pnevmatik asqı** (istifadəçi, "Kirvə"): yalnız qabaq yox, bütün kuzov yerə paralel və tədricən, normal hündürlüyünə qədər qalxır. Təkərlər yerdə qalır, maşın həddindən artıq hündür olmur, proporsiyası dəyişmir.
- **Telefon səhnəsi** (istifadəçi, "Kirvə"): nömrə yığılır, zəng çalır, cavab verilir, reaksiya gəlir. Heç bir addım buraxılmır, komik pauzaya vaxt qalır.
- Danışmayanların ağzı bağlıdır, onlar mimika ilə reaksiya verir. Səs olmayan yerdə mənasız dodaq hərəkəti qətiyyən olmur (istifadəçi, "Kirvə").
- Dərs: rekvizit hekayədən çıxandan sonra referansı da çıxarılır; əks halda model onu geri qaytarır.
- Dərs: "qapı çərçivəsindən keçib" kimi hərəkət yazılmır, çərçivə üzü örtür. Qapının açıq və kadrdan kənarda olduğu yazılır.
- Dərs ("Kirvə"): maşının vəziyyəti dəyişirsə (yatır, qalxır), başlanğıc vəziyyətin öz referansı verilir və sorğuda başlanğıc və son vəziyyət ayrıca yazılır. Yalnız söz kifayət etmir.
- Dərs ("Kirvə"): maşın içi kadrda sükanın kimin qabağında olduğu və hansı pəncərədən baxıldığı yazılır. Lövhəsi olan referans yalnız o lövhə lazım olanda verilir.
- Dərs: təhlükəsizlik rədd cavabı səhv ola bilər; kredit qayıdır, sorğu başqa sözlə yazılır.

## 9. Montaj, səs fonu, musiqi
- **Keyfiyyət yoxlamasından keçməyən klip final montaja daxil edilmir.**
- Sürprizi kamera açır: finaldakı zarafat nə hookda, nə də kadrın əvvəlində görünür.
- Kadrda təsdiqlənmiş səs yazısı qalır və dodaqlara söz-söz oturdulur; klipin öz danışığı istifadə olunmur.
- Dərs ("Kirvə"): səs dodağa oturdulanda ən çox 6% sürətlənir. Sığmırsa, əvvəl sözlər arasındakı pauza qısaldılır, sonra son söz növbəti kadrın üstünə keçirilir.
- Dərs ("Kirvə"): kiçik ləkə qüsuru kadr-kadr, pulsuz təmizlənə bilər; klip buna görə yenidən çəkilmir.
- Dərs ("Kirvə", 90 saniyə): köhnə klipləri təzələrlə birləşdirəndə hər iki dostun kadrın hansı tərəfində durduğu sorğuda açıq yazılır ("solda", "sağda", "yerini dəyişmir"); yoxsa qonşu kadrlarda yerlərini dəyişirlər.
- Dərs ("Kirvə", 90 saniyə): təkrar görünən əşyanın (tort, şam) rəngi və forması hər sorğuda eyni sözlərlə və referansla verilir.
- Dərs ("Kirvə", 90 saniyə): replikanın tempi istehsaldan əvvəl ölçülür: saniyədə 5,8 hecadan yuxarı tələsik eşidilir, 4-5 heca sakit danışıqdır. Pıçıltının altında musiqi və radio çox zəif olur.
- Dialoq zamanı motor səsi 6-10 dB azalır, son sözdən sonra tədricən qayıdır, qəfil dəyişiklik yoxdur (istifadəçi, 2027-01-02, D-94).
- Hook əsas hekayədən həmişə qısa "fışşş" geri sarma keçidi ilə ayrılır; davamlı hekayənin bölümləri bir-birinə məntiqlə bağlanır, hekayə birdən-birə başlamır (D-94).
- Fonda sakit, real qaraj və həyət səsi. Yad danışıq, mırıltı, süni effekt yoxdur.
- Musiqi yalnız SERIES_MUSIC_01-dir: keçidlərdə qısa səs, danışığın altında çox zəif fon. Ən güclü zarafatda susur, outronun üstünə qoyulmur (D-80).
- Son replikadan sonra, outrodan əvvəl ən azı **1 saniyə sakit reaksiya** qalır (birinci seriyada çatmırdı).
- **Vurucu replikada tələsmək olmaz** (istifadəçi, 2027-01-02, D-95): replikadan əvvəl 0,7-1 saniyə təbii pauza, replikadan sonra qarşı tərəfin baxışı və reaksiyası, növbəti replikadan əvvəl komik pauza, son zarafatdan sonra 1-2 saniyə reaksiya. Yer çatmırsa, video uzadılır, pauza kəsilmir.
- Format **yalnız horizontal 16:9**-dur (D-84). 9:16 versiya hazırlanmır.

## 10. Göstərməzdən əvvəl yoxlama
- [ ] Hər replikada dodaqlar səslə kadr-kadr tutuşdurulub; düzgün adam danışır.
- [ ] Üzlər MASTER ilə başda, ortada, sonda eynidir; Seymurda bir ləkə var.
- [ ] Akif zarafatı ciddi sifətlə deyir; fonda iki eyni maşın yoxdur; kamera hərəkətləri müxtəlifdir (D-93).
- [ ] Danışan qarşısındakına reaksiya verir; gediş, gəliş və düşmə tam görünür; vurucu replikanın pauzaları yerindədir (D-95).
- [ ] Türk tələffüzü, artıq söz, yad səs yoxdur; lüğətdəki sözlər düzgündür.
- [ ] Kamera nə donur, nə qaçır; danışmayanlar canlıdır.
- [ ] Rekvizit, geyim, maşın və işıq kadrlar arasında uyğundur.
- [ ] Zarafatı daşıyan hərəkət səssiz də başa düşülür.
- [ ] Hekayənin müddəti təsdiqlənmiş ssenarinin müddətidir (D-92; köhnə ssenarilərdə 84 + 6 saniyə, D-84), sonda sakit an var, outro toxunulmayıb.
- [ ] 16:9 tam keyfiyyətdə, üstəgəl telefon üçün yüngül nüsxə (10-12 MB-dan az).
- [ ] Qüsurlar gizlədilmir, hər meyar ayrıca qiymətləndirilir. Xərc və qalıq yazılıb.

## 11. Təqdimat
- Ssenari, plan və hesabat çatda **bir toxunuşla kopyalanan bir mətn** kimi verilir, yalnız fayl və ya link kimi yox.
- İstifadəçiyə klip yox, tam hazır seriya göstərilir.

## 12. Etalon seriya: GR-05 «Kirvə» (istifadəçi qəbul edib, 2026-12-29)
İstifadəçi bütün seriyanı qəbul edib. Aşağıdakı prinsipləri Claude həmin videodan çıxarıb; hekayəni kopyalamaq üçün deyil, keyfiyyəti təkrarlamaq üçündür.
- Hook hadisənin ən yaxşı anıdır və final zarafatını açmır.
- Final sürprizi bir-bir açır (maşın, kəndir, evakuator), sonra hamısını bir ümumi planda göstərir.
- Ümumi, orta və yaxın plan növbələşir, kamera zarafatın cavabına doğru gedir.
- Bir işin hər addımı ayrıca görünür.
- Zərbə sözündən sonra təxminən 2 saniyə səssiz baxış qalır.
- Danışmayanlar yalnız göz və mimika ilə reaksiya verir.
- Hər yerdə sakit həyət səsi var, hər hərəkətin öz səsi var. Ən güclü zarafatın və outronun altında musiqi yoxdur.
- Hər kəsimdə əldəki əşya, maşının istiqaməti və yer yoxlanır. Yeni klip açıq daha yaxşı deyilsə, köhnəsi qalır.
- Məhdudiyyət: maşının qalxması təxminən 1,8 saniyədir və yalnız qabaq yarısı görünür. Növbəti belə səhnədə bütün kuzov görünməlidir.
