document.querySelectorAll('form[data-confirm]').forEach(form=>form.addEventListener('submit',event=>{if(!confirm(form.dataset.confirm))event.preventDefault();}));
document.querySelectorAll('[data-password]').forEach(button=>button.addEventListener('click',()=>{const input=document.getElementById(button.dataset.password);input.type=input.type==='password'?'text':'password';button.textContent=input.type==='password'?'Көрсету':'Жасыру';button.setAttribute('aria-label',input.type==='password'?'Құпиясөзді көрсету':'Құпиясөзді жасыру');}));
const menu=document.querySelector('.menu-toggle');if(menu)menu.addEventListener('click',()=>{const open=document.body.classList.toggle('menu-open');menu.setAttribute('aria-expanded',String(open));});
document.addEventListener('keydown',e=>{if(e.key==='Escape'){document.body.classList.remove('menu-open');if(menu)menu.setAttribute('aria-expanded','false');}});
document.querySelectorAll('[data-print]').forEach(b=>b.addEventListener('click',()=>window.print()));
document.querySelectorAll('[data-back]').forEach(b=>b.addEventListener('click',()=>history.back()));
const role=document.getElementById('role-select');if(role){const update=()=>document.querySelectorAll('[data-role-field]').forEach(el=>{el.hidden=el.dataset.roleField!==role.value;el.querySelector('select').required=!el.hidden;});role.addEventListener('change',update);update();}
document.querySelectorAll('form').forEach(form=>{const first=form.querySelector('input[name=password]'),second=form.querySelector('input[name=confirm]');if(first&&second){const check=()=>second.setCustomValidity(first.value===second.value?'':'Құпиясөздер сәйкес келмейді.');first.addEventListener('input',check);second.addEventListener('input',check);}});

const translations={
  ru:{process:'Как это работает',features:'Возможности',login:'Вход',register:'Регистрация ↗',heroTitle:'Контролируйте академический путь <em>наглядно.</em>',heroDescription:'Долги, расписания пересдач и реальные результаты — единое безопасное пространство для студента, преподавателя и администратора.',studentCabinet:'Открыть кабинет студента <span>↗</span>',staffLogin:'Войти как сотрудник'},
  en:{process:'How it works',features:'Features',login:'Sign in',register:'Register ↗',heroTitle:'Control your academic progress <em>clearly.</em>',heroDescription:'Debts, retake schedules and results — one secure workspace for students, teachers and administrators.',studentCabinet:'Open student workspace <span>↗</span>',staffLogin:'Sign in as staff'}
};
const languageSelect=document.getElementById('language-select');
function applyLanguage(lang){
  document.documentElement.lang=lang;
  if(lang==='kk')document.querySelectorAll('[data-i18n]').forEach(el=>{if(el.dataset.original===undefined)el.dataset.original=el.innerHTML;el.innerHTML=el.dataset.original});
  else document.querySelectorAll('[data-i18n]').forEach(el=>{
    const key=el.dataset.i18n, value=translations[lang]?.[key];
    if(value){if(el.dataset.original===undefined)el.dataset.original=el.innerHTML;el.innerHTML=value;}
  });
  localStorage.setItem('academicarm-language',lang);
  if(languageSelect)languageSelect.value=lang;
}
if(languageSelect){
  languageSelect.addEventListener('change',()=>applyLanguage(languageSelect.value));
  applyLanguage(localStorage.getItem('academicarm-language')||'kk');
}
