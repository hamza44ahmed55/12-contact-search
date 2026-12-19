/* The page: type a name, see who matches, and see what the search cost.

   The list on the page is made up here, in the browser, from invented names: no real
   contact is on it. Loading your own CSV reads the file in the tab and keeps it there. */
(function () {
  'use strict';

  const TEXT = {
    ar: {
      title: 'بحث في الأسماء',
      lede: 'اكتب أول حروف الاسم، أو أي كلمة منه، وشوف النتيجة في خطوات قليلة بدل ما تقرا كل الأسماء.',
      lang: 'EN',
      searchHeading: 'دور على حد',
      placeholder: 'اكتب اسم…',
      byStart: 'بيبدأ بـ',
      byWord: 'أي كلمة',
      sample: '٦٠٠ اسم في القايمة',
      own: 'حمّل ملفك',
      privacy: 'القايمة اللي على الصفحة أسماء متألّفة مش حقيقية، ولو حمّلت ملفك بيتقرا في المتصفح بس ومش بيترفع.',
      resultHeading: 'النتيجة',
      comparisons: 'مقارنات',
      instead: 'لو قارنّا بكل اسم',
      names: 'اسم في القايمة',
      found: 'لقينا',
      nobody: 'مفيش حد بالاسم ده. أقرب الأسماء:',
      position: 'ترتيبه',
      keep: 'فاضي',
      loadFailed: 'مقدرناش نقرا الملف ده.',
      noName: 'الملف مفيهوش عمود اسم.',
      foot: 'الفكرة: ترتيب الأسماء مرة واحدة بيخلّي البحث يقفّش في نص القايمة ويرجع، فبدل ما تعدّي على كل اسم بتقارن حوالين ٨ أو ١٠ مرات.',
      sourceOwn: 'الأسماء اللي في الملف بتاعك',
      sourceSample: 'أسماء متألّفة للعرض',
    },
    en: {
      title: 'Contact search',
      lede: 'Type the start of a name, or any word in it, and get the answer in a few steps instead of reading every name.',
      lang: 'ع',
      searchHeading: 'Find someone',
      placeholder: 'Type a name…',
      byStart: 'starts with',
      byWord: 'any word',
      sample: '600 names in the list',
      own: 'Load your file',
      privacy: 'The list on this page is invented names, not real contacts. If you load your own file it is read in the browser and never uploaded.',
      resultHeading: 'The answer',
      comparisons: 'comparisons',
      instead: 'reading every name',
      names: 'names in the list',
      found: 'Found',
      nobody: 'Nobody by that name. The names next to it:',
      position: 'position',
      keep: 'empty',
      loadFailed: 'That file could not be read.',
      noName: 'That file has no name column.',
      foot: 'The idea: sorting the names once lets a search look in the middle and halve the list each time, so it lands in about 8 to 10 comparisons instead of one per name.',
      sourceOwn: 'the names in your file',
      sourceSample: 'invented names for the demo',
    },
  };

  /* 600 invented names, built from these pieces, so the page has something to search
     without shipping anybody's address book. */
  const LATIN_FIRST = ['Hamza', 'Ahmed', 'Mona', 'Sara', 'Youssef', 'Layla', 'Omar', 'Nour', 'Khaled',
    'Dina', 'Mostafa', 'Aya', 'Tarek', 'Hana', 'Bilal', 'Rania', 'Sami', 'Farida', 'Adel', 'Ghada'];
  const LATIN_LAST = ['Ahmed', 'Hassan', 'Sayed', 'Ibrahim', 'Fahmy', 'Nabil', 'Rashad', 'Kamal',
    'Sorour', 'Helmy', 'Zaki', 'Mansour', 'Shafik', 'Gaber', 'Tawfik', 'Ashour', 'Ramzy', 'Lotfy'];
  const ARABIC_FIRST = ['أحمد', 'مصطفى', 'فاطمة', 'محمود', 'سلمى', 'إبراهيم', 'ياسمين', 'كريم', 'هبة', 'عمرو'];
  const ARABIC_MIDDLE = ['إبراهيم', 'محمود', 'سيد', 'علي', 'فؤاد', 'رمضان'];
  const ARABIC_LAST = ['عبد الله', 'الشريف', 'حسن', 'صابر', 'منصور', 'فؤاد', 'رمضان', 'شعبان'];
  const LATIN_MIDDLE = ['James', 'Marie', 'Ali', 'Samir', 'Rose', 'Tarek'];

  /* Names are invented and kept within one script, the way a real list usually is.
     The pieces are picked from a mixed seed rather than by arithmetic on the index,
     so consecutive names do not fall into a repeating pattern. */
  function mix(value) {
    let number = (value + 0x9e3779b9) >>> 0;
    number ^= number >>> 16;
    number = Math.imul(number, 0x21f0aaad);
    number ^= number >>> 15;
    number = Math.imul(number, 0x735a2d97);
    number ^= number >>> 15;
    return number >>> 0;
  }

  function samplePeople(count) {
    const people = [];
    for (let index = 0; index < count; index += 1) {
      const arabic = index % 3 === 2;
      const pick = (list, salt) => list[mix(index * 31 + salt) % list.length];
      const first = arabic ? pick(ARABIC_FIRST, 3) : pick(LATIN_FIRST, 3);
      const middle = arabic ? pick(ARABIC_MIDDLE, 9) : pick(LATIN_MIDDLE, 9);
      const last = arabic ? pick(ARABIC_LAST, 17) : pick(LATIN_LAST, 17);
      people.push({
        name: first + ' ' + middle + ' ' + last,
        phone: '0100' + String(100000 + index).slice(0, 6),
        email: 'person' + index + '@example.test',
      });
    }
    return people;
  }

  let lang = 'ar';
  let mode = 'word';
  let index = null;
  let source = 'sample';
  let lastQuery = '';

  const el = (id) => document.getElementById(id);
  const t = () => TEXT[lang];

  function setLang(next) {
    lang = next;
    document.documentElement.lang = lang === 'ar' ? 'ar' : 'en';
    document.documentElement.dir = lang === 'ar' ? 'rtl' : 'ltr';
    document.title = t().title;
    el('title').textContent = t().title;
    el('lede').textContent = t().lede;
    el('lang-button').textContent = t().lang;
    el('search-heading').textContent = t().searchHeading;
    el('q').placeholder = t().placeholder;
    el('mode-start').textContent = t().byStart;
    el('mode-word').textContent = t().byWord;
    el('pick').textContent = t().own;
    el('privacy').textContent = t().privacy;
    el('result-heading').textContent = t().resultHeading;
    el('foot').textContent = t().foot;
    el('lbl-comparisons').textContent = t().comparisons;
    el('lbl-linear').textContent = t().instead;
    el('sample').textContent = t().names;
    el('source').textContent = source === 'sample' ? t().sourceSample : t().sourceOwn;
    el('lang-button').setAttribute('aria-label', lang === 'ar' ? 'English' : 'العربية');
    if (lastQuery) run(lastQuery);
  }

  function useIndex(people, from) {
    index = contactEngine.buildIndex(people);
    source = from;
    el('source').textContent = from === 'sample' ? t().sourceSample : t().sourceOwn;
    el('count').textContent = String(index.contacts.length);
  }

  function setMode(next) {
    mode = next;
    el('mode-start').classList.toggle('on', mode === 'prefix');
    el('mode-word').classList.toggle('on', mode === 'word');
    if (lastQuery) run(lastQuery);
  }

  function personLine(person, position) {
    const row = document.createElement('div');
    row.className = 'person';
    const name = document.createElement('b');
    name.textContent = person.name;
    row.appendChild(name);
    const where = document.createElement('span');
    where.className = 'where';
    where.dir = 'ltr';
    where.textContent = '#' + (position + 1);
    row.appendChild(where);
    if (person.phone) {
      const phone = document.createElement('span');
      phone.className = 'phone';
      phone.dir = 'ltr';
      phone.textContent = person.phone;
      row.appendChild(phone);
    }
    return row;
  }

  function render(answer) {
    const box = el('results');
    box.textContent = '';
    const head = document.createElement('p');
    head.className = 'count-line';
    if (answer.matches.length) {
      head.textContent = t().found + ': ' + answer.matches.length;
      box.appendChild(head);
      answer.matches.forEach((match) => box.appendChild(personLine(match.person, match.position)));
    } else {
      head.textContent = t().nobody;
      box.appendChild(head);
      contactEngine.near(index, answer.query, 2).matches
        .forEach((match) => box.appendChild(personLine(match.person, match.position)));
    }
    el('comparisons').textContent = String(answer.counters.comparisons);
    el('linear').textContent = String(answer.counters.linear);
    el('result-card').classList.remove('hidden');
  }

  function run(query) {
    lastQuery = query;
    if (!query.trim()) {
      el('result-card').classList.add('hidden');
      return;
    }
    try {
      const answer = mode === 'prefix'
        ? contactEngine.prefix(index, query, 8)
        : contactEngine.anyWord(index, query, 8);
      render(answer);
    } catch (problem) {
      el('result-card').classList.add('hidden');
      el('error').textContent = problem.message || t().loadFailed;
      el('error').classList.remove('hidden');
    }
  }

  /* A CSV with a name column, read in the tab. Nothing leaves the browser. */
  async function loadFile(file) {
    const text = await file.text();
    const people = contactEngine.peopleFromCsv(text);
    if (!people.length) throw new Error(t().noName);
    useIndex(people, 'own');
  }

  el('lang-button').addEventListener('click', () => setLang(lang === 'ar' ? 'en' : 'ar'));
  el('mode-start').addEventListener('click', () => setMode('prefix'));
  el('mode-word').addEventListener('click', () => setMode('word'));
  el('q').addEventListener('input', (event) => run(event.target.value));
  el('files').addEventListener('change', async (event) => {
    const file = (event.target.files || [])[0];
    if (!file) return;
    try {
      el('error').classList.add('hidden');
      await loadFile(file);
    } catch (problem) {
      el('error').textContent = problem.message || t().loadFailed;
      el('error').classList.remove('hidden');
    }
  });

  useIndex(samplePeople(600), 'sample');
  setMode('word');
  setLang('ar');
}());
