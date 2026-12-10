# AcademicARM

AcademicARM — студенттердің академиялық қарыздарын, қайта тапсыру кестесін және оқу нәтижелерін басқаруға арналған Flask жүйесі.

## Негізгі мүмкіндіктер

- студенттің ашық тіркелуі және жеке кабинеті;
- admin, coordinator, teacher және student рөлдері;
- академиялық қарызды автоматты анықтау;
- қайта тапсыру сеансын жоспарлау және жазу;
- баға/нәтиже енгізу және автоматты қарызды жабу;
- пайдаланушыларды басқару және admin аудит журналы;
- SQL Server деректер базасы;
- қазақша интерфейс, сондай-ақ қосымша RU/EN таңдауы.

## Техникалық стек

- Python 3.14 / Flask
- Microsoft SQL Server
- ODBC Driver 18 for SQL Server
- HTML, CSS және JavaScript
- Waitress сервері

## SQL Server Management Studio арқылы орнату

1. SSMS-те SQL Server instance қосыңыз.
2. Windows Authentication немесе SQL Authentication қолданатын баптауды `.env` файлына енгізіңіз.
3. Қауқым:

```powershell
SETUP.cmd
```

4. SETUP батырмасы `.env.example` негізінде `.env` жасайды және SQL Server параметрлерін сұрайды.
5. Әкімші тіркелгісі орнатылғаннан кейін:

```powershell
START.cmd
```

Басты бет: `http://127.0.0.1:5080/`

## Қолданбаға кіру

- Студент: `/register` бетінде Email, аты-жөні және құпиясөз арқылы тіркеледі.
- Әкімші: `/login` бетіне `.env` ішіндегі `LOCAL_ADMIN_EMAIL` және `LOCAL_ADMIN_PASSWORD` деректерін енгізеді.
- Әкімші панелі: кіруден кейін `/admin/users` және `/admin/audit`.
- Қызметкерлерді әкімші `/admin/users/new` бетінен жасай алады.

## SQL скрипттері

- `sql/01_schema.sql` — деректер қоры мен 15 кесте;
- `sql/02_demo.sql` — дайын топ, пән және студент деректері;
- `sql/03_verify.sql` — тексеру сұраныстары.

## Тест

```powershell
& ".\.venv\Scripts\python.exe" -m pytest tests/test_system.py -q
```

## GitHub

`https://github.com/zhumaseitoverasyl-boop/AcademicARM`
