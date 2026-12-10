from pathlib import Path
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "AcademicARM_Жұмасейтов_Ерасыл_есебі.docx"

doc = Document()
section = doc.sections[0]
section.top_margin = Inches(0.55)
section.bottom_margin = Inches(0.55)
section.left_margin = Inches(0.75)
section.right_margin = Inches(0.75)

styles = doc.styles
styles["Normal"].font.name = "Times New Roman"
styles["Normal"].font.size = Pt(11)
styles["Normal"].paragraph_format.line_spacing = 1.15
for name, size, color in (("Title", 22, "3F3A68"), ("Heading 1", 16, "3F3A68"), ("Heading 2", 13, "6955DF")):
    style = styles[name]
    style.font.name = "Times New Roman"
    style.font.size = Pt(size)
    style.font.color.rgb = RGBColor.from_string(color)
    style.font.bold = True

def add_page_number(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    fld_instr = OxmlElement("w:instrText")
    fld_instr.set(qn("xml:space"), "preserve")
    fld_instr.text = "PAGE"
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(fld_instr)
    run._r.append(fld_end)

def heading(text, level=1):
    doc.add_heading(text, level=level)

def paragraph(text, bold_prefix=None):
    p = doc.add_paragraph()
    if bold_prefix and text.startswith(bold_prefix):
        p.add_run(bold_prefix).bold = True
        p.add_run(text[len(bold_prefix):])
    else:
        p.add_run(text)
    return p

def bullets(items):
    for item in items:
        doc.add_paragraph(item, style="List Bullet")

def table(headers, rows, widths=None):
    t = doc.add_table(rows=1, cols=len(headers))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.style = "Table Grid"
    for i, header in enumerate(headers):
        cell = t.rows[0].cells[i]
        cell.text = header
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        for run in cell.paragraphs[0].runs:
            run.bold = True
            run.font.color.rgb = RGBColor(255, 255, 255)
        shading = OxmlElement("w:shd")
        shading.set(qn("w:fill"), "6955DF")
        cell._tc.get_or_add_tcPr().append(shading)
    for row in rows:
        cells = t.add_row().cells
        for i, value in enumerate(row):
            cells[i].text = str(value)
    if widths:
        for row in t.rows:
            for i, width in enumerate(widths):
                row.cells[i].width = Inches(width)
    doc.add_paragraph()
    return t

def chapter(text):
    doc.add_page_break()
    heading(text, 1)

# Title page
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = p.add_run("ҚАЗАҚСТАН РЕСПУБЛИКАСЫНЫҢ БІЛІМ ЖӘНЕ ҒЫЛЫМ МИНИСТРЛІГІ")
r.bold = True
r.font.size = Pt(12)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.add_run("\nКУРСТЫҚ ЖОБА").bold = True

doc.add_paragraph("")
title = doc.add_paragraph()
title.alignment = WD_ALIGN_PARAGRAPH.CENTER
title.paragraph_format.space_before = Pt(35)
run = title.add_run("ACADEMICARM\nАКАДЕМИЯЛЫҚ ҚАРЫЗДАРДЫ ЖӘНЕ ҚАЙТА ТАПСЫРУ КЕСТЕСІН БАСҚАРУ ЖҮЙЕСІ")
run.bold = True
run.font.size = Pt(20)
run.font.color.rgb = RGBColor.from_string("6955DF")

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(35)
p.add_run("Орындаған: Жұмасейтов Ерасыл\nТобы: ____________________\nЖетекшісі: ____________________")

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(80)
p.add_run("2026")

doc.add_page_break()
heading("МАЗМҰНЫ")
for text in [
    "КІРІСПЕ",
    "1. ЖОБАҒА ТАЛДАУ ЖӘНЕ НЕГІЗДЕМЕ",
    "2. ЖҮЙЕНІҢ ҚҰРЫЛЫМЫ ЖӘНЕ БАЗА МОДЕЛІ",
    "3. ФУНКЦИЯЛАРДЫ ЖҮЗЕГЕ АСЫРУ",
    "4. ТЕСТІЛЕУ ЖӘНЕ НӘТИЖЕЛЕР",
    "5. ҚОРЫТЫНДЫ",
    "ПАЙДАЛАНЫЛҒАН ӘДЕБИЕТТЕР",
    "ҚОСЫМШАЛАР",
]:
    doc.add_paragraph(text)

chapter("КІРІСПЕ")
paragraph("AcademicARM — студенттердің академиялық қарыздарын, қайта тапсыру сессияларын және оқу нәтижелерін басқаруға арналған веб-жүйе. Жоба студентке өз дерегін ашық тіркелуден кейін көруге, оқытушыға бағалау жүргізуге, жауапты қызметкерге академиялық процесті басқаруға және әкімшіге жүйелік пайдаланушыларды бақылауға мүмкіндік береді.")
paragraph("Жобаға қойған негізгі мақсат — төмен баға немесе емтиханға қатыспау нәтижесінде пайда болатын академиялық қарыздың есепке алуын, қайта тапсыру кестесін және нәтижені бірыңғай SQL Server деректер ортасында жүргізу.")
paragraph("Негізгі міндеттер:")
bullets([
    "студент, оқытушы, жауапты қызметкер және әкімші рөлдерін бөлу;",
    "тіркелу, кіру, құпиясөз және сеанс қауіпсіздігін қамтамасыз ету;",
    "баға шегін ескеріп қарызды автоматты анықтау;",
    "қайта тапсыру сеансын жоспарлау және орын сыйымдылығын бақылау;",
    "нәтижені сақтау, тарихты жүргізу және аудитті жүзеге асыру;",
    "заманауи үшөлшемді детальдары бар responsive интерфейс құру;",
    "жобаны GitHub-қа жариялау және нақты есеп дайындау.",
])

chapter("1. ЖОБАҒА ТАЛДАУ ЖӘНЕ НЕГІЗДЕМЕ")
heading("1.1. Пәндік облысты талдау", 2)
paragraph("Академиялық қарызды басқаруда қағаз тізілімдері деректі жоғалтуды, мерзімнің өтуін байқамауды және рөлдер арасында жауапкершілік қақтығысын туғызады. AcademicARM осы процестерді бірыңғай жұмыс кеңістігіне аударады.")
heading("1.2. Пайдаланушы рөлдері", 2)
table(["Рөл", "Негізгі мүмкіндіктер"], [
    ("Student", "Қарыздарды көру, қайта тапсыруға жазылу, нәтижені және профильді басқару"),
    ("Teacher", "Өз пәндері бойынша баға жіберу және ведомостьты жүргізу"),
    ("Coordinator", "Студенттерді, топтарды, пәндерді және сеанс кестесін басқару"),
    ("Admin", "Пайдаланушыларды бұғаттау/қосу, рөлді тағайындау және аудит журналын қарау"),
])
heading("1.3. Негізгі технологиялар", 2)
table(["Құрамдас", "Қолданылуы"], [
    ("Python / Flask", "Маршруттар, сервер логикасы және шаблондар"),
    ("Microsoft SQL Server", "Негізгі деректер базасы"),
    ("pyodbc", "ODBC арқылы SQL Server қосылымы"),
    ("HTML / CSS / JavaScript", "Responsive интерфейс және тіл таңдауы"),
    ("Waitress", "Windows ортасында веб-қызметті іске қосу"),
])

chapter("2. ЖҮЙЕНІҢ ҚҰРЫЛЫМЫ ЖӘНЕ БАЗА МОДЕЛІ")
heading("2.1. Жүйелік архитектура", 2)
paragraph("Жоба үш деңгейлі архитектура бойынша жасалған: presentation (Flask templates және browser), application (auth, web және services), data (SQL Server). Барлық жазу операциялары db.transaction контексімен транзакциялық орындалады.")
heading("2.2. SQL Server деректер моделі", 2)
paragraph("AcademicARM деректер қоры 16 негізгі кестеден тұрады. Негізгі кестелер: Roles, Users, Students, StudentGroups, Teachers, Subjects, Courses, ClassSchedules, Enrollments, Debts, RetakeSessions, RetakeBookings, DebtEvents, AuditLog, RateLimits және PasswordResetTokens.")
table(["Кесте", "Мақсаты"], [
    ("Users", "Пайдаланушы тіркелгісі, рөлі және password hash"),
    ("Students / StudentGroups", "Студент дерегі және оқу тобы"),
    ("Subjects / Courses", "Пән, курс және өту шегі"),
    ("ClassSchedules", "Аптаның күні, басталу/аяқталу уақыты, аудитория және сабақ түрі"),
    ("Debts", "Академиялық қарыздың ағымдағы күйі"),
    ("RetakeSessions / RetakeBookings", "Қайта тапсыру кестесі мен жазылым"),
    ("DebtEvents / AuditLog", "Қарыз және әкімшілік әрекеттер тарихы"),
])
heading("2.3. Қауіпсіздік шаралары", 2)
bullets([
    "Werkzeug scrypt құпиясөз хештеу;",
    "CSRF токені бар POST формалары;",
    "HTTP-only және SameSite session cookie;",
    "рөлдерге негізделген маршрут шектеулері;",
    "кіру және тіркелу әрекетіне rate limit;",
    "қате сеанс пен password hash өзгерген жағдайда session invalidate;",
    "SQL параметрлері мен транзакциялық жазу.",
])

chapter("3. ФУНКЦИЯЛАРДЫ ЖҮЗЕГЕ АСЫРУ")
heading("3.1. Негізгі интерфейс", 2)
paragraph("Басты бет AcademicARM брендін, төрт рөлдің жұмыс кеңістігін, төрт қадамды процесті, 3D кітабы бар оқу композициясын және жеке профильге өтетін батырмаларды ұсынады.")
landing_shot = ROOT / "docs" / "screenshots" / "landing-page.png"
if landing_shot.exists():
    doc.add_picture(str(landing_shot), width=Inches(6.7))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph("Сурет 1 — AcademicARM басты бетінің интерфейсі.")
heading("3.2. Тіркелу және кіру", 2)
paragraph("Студент `/register` маршруты арқылы Email, аты-жөні, телефон және құпиясөзді енгізіп, бірден студент рөлімен тіркеледі. Дәл сол Email Users және Students кестесінде тек бірегей болуы үшін тексеріледі.")
paragraph("Әкімші `/login` бетіне `.env` ішіндегі `LOCAL_ADMIN_EMAIL` және `LOCAL_ADMIN_PASSWORD` мәндерімен кіреді. Барлық қызметкерлерді `/admin/users/new` панелі арқылы құруға болады.")
login_shot = ROOT / "docs" / "screenshots" / "login-page.png"
if login_shot.exists():
    doc.add_picture(str(login_shot), width=Inches(6.7))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph("Сурет 2 — AcademicARM жүйесіне кіру интерфейсі.")
table(["Ағым", "Нәтиже"], [
    ("Бос форма жіберу", "Қажетті өрістерге HTML және сервер тексерулері беріледі"),
    ("Қате Email пішімі", "Email дұрыс пішінде болу шарты тексеріледі"),
    ("Күші аз құпиясөз", "12–128 таңба және кемінде әріп пен сан талап етіледі"),
    ("Қайталанған Email", "Екі рет тіркелу блокталады"),
    ("Екі құпиясөз ұқсамауы", "Қайталау тексерілмес бұрын қате хабары беріледі"),
])
heading("3.3. Әкімші панелі", 2)
paragraph("Әкімші панелі екі негізгі бөлімнен тұрады: пайдаланушылар тізімі және аудит журналы. Пайдаланушыны жоюдың орнына қолжетімділік күйі SecurityVersion бірге өшіріліп/қосылады.")
heading("3.4. SQL Server орнату", 2)
paragraph("SSMS ашылады. SETUP.cmd орнату барысында 01_schema.sql деректер қорын, кестелер мен рөлдерді жасайды. 02_demo.sql демонстрациялық деректерді, ал 04_academic_schedule.sql пәндер мен апталық кестені орнатады. manage.py check-db SQL Server қосылымын тексереді.")
heading("3.5. Апталық сабақ кестесі және хабарламалар", 2)
paragraph("Топқа бекітілген апталық сабақ кестесі `/timetable` бетінде көрсетіледі; студент тек өз тобының, оқытушы өз пәндерінің, ал әкімші/үйлестіруші толық кестені көреді. `/notifications` беті тек нақты ашық немесе жоспарланған академиялық қарыздар болғанда хабарлама жасайды. Алдын ала кестедегі күн/сағат пен бөлмелер пайдаланушының рұқсаты бойынша жобалық уақыт ретінде таңдалған және ресми кестемен салыстыруды қажет етеді.")

chapter("4. ТЕСТІЛЕУ ЖӘНЕ НӘТИЖЕЛЕР")
heading("4.1. Автоматтандырылған тестілер", 2)
paragraph("Жүйенің test_system.py нұсқасында тіркелу, кіру, құпиясөз, рөлдер, SQL транзакциясы, қарыздар, кестелер, рейтинг шекарасы және әкімші маршруттары тексерілді.")
table(["Көрсеткіш", "Нәтиже"], [
    ("Тест саны", "30"),
    ("Өтуі", "30/30"),
    ("SQL Server кестелері", "16"),
    ("Foreign key саны", "21"),
    ("Апталық сабақ жазбалары", "18"),
    ("Тіркелу браузер арқылы", "Сәтті"),
    ("Әкімші users маршруты", "HTTP 200"),
    ("Әкімші audit маршруты", "HTTP 200"),
])
heading("4.2. Тірі браузер тексеруі", 2)
paragraph("Тірі серверде жаңа студент тіркелді; браузер студенттік dashboard бетіне қайта бағытталды және «Тіркелу сәтті аяқталды» хабарын көрсетті. Әкімші users және audit маршруттарына кіру HTTP 200 статусымен расталды.")
paragraph("Қарыз хабарламалары нақты ашық/жоспарланған қарыздардан құрылады; профильге жалған қарыз енгізілмейді. Апталық сабақ кестесі скриншотта көрсетілген топтар мен оқытушыларға негізделіп жасалды; уақыт пен бөлме осы жобаға алдын ала таңдалған.")

chapter("5. ҚОРЫТЫНДЫ")
paragraph("AcademicARM жобасында academic debt lifecycle толық жасалды: студент ашық тіркеледі, баға бойынша қарыз анықталады, қайта тапсыру кестесі тағайындалады, нәтиже сақталады және қарыз күйі автоматты жаңартылады.")
paragraph("Жүйеде admin, coordinator, teacher және student рөлдері бөлек жұмыс істейді. SQL Server 15 кестеден және 20 foreign key байланысынан тұратын деректер ортамен бекітілген.")
paragraph("Интерфейс AcademicARM брендіне қайта жасалды, 3D оқу детальдары, 3D әсер, тіл таңдауы, responsive күй және нақты панельдер қосылды.")
paragraph("GitHub репозиторийі: https://github.com/zhumaseitoverasyl-boop/AcademicARM")

chapter("ПАЙДАЛАНЫЛҒАН ӘДЕБИЕТТЕР")
bullets([
    "Flask Documentation — https://flask.palletsprojects.com/",
    "Microsoft SQL Server Documentation — https://learn.microsoft.com/sql/",
    "pyodbc Documentation — https://github.com/mkleehammer/pyodbc",
    "Werkzeug Documentation — https://werkzeug.palletsprojects.com/",
    "GitHub Documentation — https://docs.github.com/",
])

chapter("ҚОСЫМШАЛАР")
heading("Қосымша A. Орнату реті", 2)
bullets([
    "SETUP.cmd іске қосылады;",
    "SQL Server қосылым параметрлері `.env` ішіне енгізіледі;",
    "manage.py configure құпия SECRET_KEY жасайды;",
    "manage.py bootstrap-local schema, demo және local admin құрады;",
    "START.cmd жүйені `127.0.0.1:5080` портында іске қосады.",
])
heading("Қосымша B. Әкімшіге кіру", 2)
paragraph("Браузерде `/login` бетіне өтіп, `.env` ішіндегі LOCAL_ADMIN_EMAIL және LOCAL_ADMIN_PASSWORD мәндерін енгізу керек. Сәтті кіруден кейін кез келген admin панелі қолжетімді болады:")
bullets([
    "`/admin/users` — пайдаланушыларды басқару;",
    "`/admin/users/new` — coordinator, teacher немесе студент пайдаланушысын жасау;",
    "`/admin/audit` — жүйелік әрекеттер журналын қарау.",
])
heading("Қосымша C. Тіркелу тәртібі", 2)
bullets([
    "Басты беттегі «Тіркелу» батырмасын басу;",
    "Аты-жөні, email және құпиясөзді енгізу;",
    "құпиясөзді қайталау;",
    "форма сәтті жіберілгеннен кейін студент кабинетін ашу;",
    "студент дерегі admin/coordinator арқылы расталған соң оқу пәніне байланыс орнату.",
])

# Header/footer
for sec in doc.sections:
    header = sec.header.paragraphs[0]
    header.text = "AcademicARM — академиялық қарыздар жүйесі"
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    footer = sec.footer.paragraphs[0]
    add_page_number(footer)

doc.save(OUT)
print(OUT)
