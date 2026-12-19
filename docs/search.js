/* The page's engine: the same rules as the Python package.

   Every name is reduced to one spelling, the list is sorted once, and a search is a
   binary search on that order. The counters come back with the answer so the page can
   show what the search cost against what reading every name would have cost.

   The rules are the ones a person means when they type a name: the alef forms are one
   letter, the small marks and the stretching line are dropped, ة is ه, ى is ي, Latin
   accents are dropped, and case does not matter. */
'use strict';

const DROP = /[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]/g;
const UNIFY = {
  'أ': 'ا', 'إ': 'ا', 'آ': 'ا', 'ٱ': 'ا', 'ٲ': 'ا', 'ٳ': 'ا',
  'ى': 'ي', 'ئ': 'ي', 'ؤ': 'و', 'ة': 'ه',
  '٠': '0', '١': '1', '٢': '2', '٣': '3', '٤': '4',
  '٥': '5', '٦': '6', '٧': '7', '٨': '8', '٩': '9',
  '\u200c': '', '\u200d': '', '\u200e': '', '\u200f': '',
};

function normalize(text) {
  let out = String(text).normalize('NFKC');
  out = out.replace(DROP, '');
  out = Array.from(out).map((letter) => UNIFY[letter] || letter).join('');
  out = out.normalize('NFKD').replace(/[\u0300-\u036f]/g, '');
  out = out.toLowerCase();
  out = out.replace(/[^\p{L}\p{N}\s]+/gu, ' ');
  return out.replace(/\s+/g, ' ').trim();
}

function words(text) {
  return normalize(text).split(' ').filter(Boolean);
}

function byName(left, right) {
  if (left.key !== right.key) return left.key < right.key ? -1 : 1;
  if (left.name !== right.name) return left.name < right.name ? -1 : 1;
  if (left.phone !== right.phone) return left.phone < right.phone ? -1 : 1;
  return 0;
}

/* people: [{ name, phone, email }] -> { contacts, words, wordKeys } */
function buildIndex(people) {
  const contacts = people
    .map((person) => ({ name: person.name, phone: person.phone || '', email: person.email || '',
      key: normalize(person.name), parts: words(person.name) }))
    .filter((person) => person.key.length > 0)
    .sort(byName);
  const lookup = new Map();
  contacts.forEach((person, position) => {
    person.parts.forEach((part) => {
      if (!lookup.has(part)) lookup.set(part, []);
      lookup.get(part).push(position);
    });
  });
  return { contacts, words: lookup, wordKeys: Array.from(lookup.keys()).sort() };
}

function lowerBound(keys, target, counters) {
  let low = 0;
  let high = keys.length;
  while (low < high) {
    const middle = (low + high) >> 1;
    counters.comparisons += 1;
    if (keys[middle] < target) low = middle + 1;
    else high = middle;
  }
  return low;
}

function need(query) {
  const key = normalize(query);
  if (!key) throw new Error('empty');
  return key;
}

function prefix(index, query, limit = 20) {
  const key = need(query);
  const counters = { comparisons: 0, linear: index.contacts.length };
  const keys = index.contacts.map((person) => person.key);
  let at = lowerBound(keys, key, counters);
  const found = [];
  while (at < keys.length) {
    counters.comparisons += 1;
    if (!keys[at].startsWith(key)) break;
    found.push({ person: index.contacts[at], position: at });
    at += 1;
    if (limit && found.length >= limit) break;
  }
  return { query, mode: 'prefix', matches: found, counters };
}

function anyWord(index, query, limit = 20) {
  const parts = words(query);
  if (!parts.length) throw new Error('empty');
  const counters = { comparisons: 0, linear: index.contacts.length * parts.length };
  const scored = new Map();
  parts.forEach((part) => {
    let at = lowerBound(index.wordKeys, part, counters);
    while (at < index.wordKeys.length) {
      counters.comparisons += 1;
      if (!index.wordKeys[at].startsWith(part)) break;
      index.words.get(index.wordKeys[at]).forEach((position) => {
        if (!scored.has(position)) scored.set(position, new Set());
        scored.get(position).add(part);
      });
      at += 1;
    }
  });
  const order = Array.from(scored.keys()).sort((left, right) => {
    const gap = scored.get(right).size - scored.get(left).size;
    return gap !== 0 ? gap : byName(index.contacts[left], index.contacts[right]);
  });
  const found = (limit ? order.slice(0, limit) : order)
    .map((position) => ({ person: index.contacts[position], position }));
  return { query, mode: 'word', matches: found, counters };
}

function near(index, query, limit = 5) {
  const key = need(query);
  const counters = { comparisons: 0, linear: index.contacts.length };
  const keys = index.contacts.map((person) => person.key);
  const at = lowerBound(keys, key, counters);
  const low = Math.max(0, at - limit);
  const high = Math.min(keys.length, at + limit + 1);
  const found = [];
  for (let position = low; position < high; position += 1) {
    found.push({ person: index.contacts[position], position });
  }
  return { query, mode: 'near', matches: found, counters };
}

/* A small CSV reader: a name like "Sayed, Ahmed" is one field, not two, and a
   doubled quote inside a quoted field is one quote. */
function parseCsv(text) {
  const rows = [];
  let row = [];
  let cell = '';
  let quoted = false;
  for (let index = 0; index < text.length; index += 1) {
    const letter = text[index];
    if (quoted) {
      if (letter === '"') {
        if (text[index + 1] === '"') {
          cell += '"';
          index += 1;
        } else {
          quoted = false;
        }
      } else {
        cell += letter;
      }
    } else if (letter === '"') {
      quoted = true;
    } else if (letter === ',') {
      row.push(cell);
      cell = '';
    } else if (letter === '\n') {
      row.push(cell);
      rows.push(row);
      row = [];
      cell = '';
    } else if (letter !== '\r') {
      cell += letter;
    }
  }
  if (cell.length || row.length) {
    row.push(cell);
    rows.push(row);
  }
  return rows.filter((cells) => cells.some((value) => value.trim().length > 0));
}

/* [{ name, phone, email }] from a CSV the visitor picked. The header may name its
   columns in any order, or be missing entirely. */
function peopleFromCsv(text) {
  const rows = parseCsv(text);
  if (!rows.length) return [];
  let order = ['name', 'phone', 'email'];
  let start = 0;
  const header = rows[0].map((cell) => cell.trim().toLowerCase());
  const known = ['name', 'phone', 'email'];
  if (header.some((cell) => known.includes(cell))) {
    // A first row that names any of the columns is a header, even if it forgot the
    // name column, in which case the file is refused rather than read as data.
    order = header.map((cell) => (known.includes(cell) ? cell : 'skip'));
    start = 1;
    if (!order.includes('name')) throw new Error('no name column');
  }
  const people = [];
  for (let index = start; index < rows.length; index += 1) {
    const person = { name: '', phone: '', email: '' };
    rows[index].forEach((cell, position) => {
      if (position < order.length && order[position] !== 'skip') person[order[position]] = cell.trim();
    });
    if (person.name) people.push(person);
  }
  return people;
}

const contactEngine = { normalize, words, buildIndex, prefix, anyWord, near, parseCsv, peopleFromCsv };

if (typeof module !== 'undefined' && module.exports) module.exports = contactEngine;
