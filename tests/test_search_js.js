/* The page's engine on cases built here, so the rules are checked rather than
   assumed. Run with: node tests/test_search_js.js */
'use strict';

const assert = require('assert');
const path = require('path');

const engine = require(path.join(__dirname, '..', 'docs', 'search.js'));

let checks = 0;
function is(actual, want, message) {
  assert.deepStrictEqual(actual, want, message);
  checks += 1;
}

function people(names) {
  return names.map((name) => ({ name, phone: '', email: '' }));
}

async function main() {
  is(engine.normalize('أحمد'), 'احمد', 'the alef forms are one letter');
  is(engine.normalize('إحمد'), 'احمد', 'and the hamza under it too');
  is(engine.normalize('أَحْمَد'), 'احمد', 'the small marks are dropped');
  is(engine.normalize('محـــمد'), 'محمد', 'the stretching line is dropped');
  is(engine.normalize('مصطفى'), 'مصطفي', 'ى is ي');
  is(engine.normalize('فاطمة'), 'فاطمه', 'ة is ه');
  is(engine.normalize('José  AL-Sayed'), 'jose al sayed', 'latin case and accents do not matter');
  is(engine.normalize('  Al   Sayed, '), 'al sayed', 'punctuation and spaces do not matter');
  is(engine.normalize('...'), '', 'a name of punctuation only is empty');

  const index = engine.buildIndex(people(['Hamza Ahmed', 'Hamza Fahmy', 'Mona Fahmy', 'Mona Ahmed',
    'أحمد زكي', 'أسماء عبد الله', 'Youssef Nabil', 'Zaki Mansour']));

  is(index.contacts.map((person) => person.name),
    ['Hamza Ahmed', 'Hamza Fahmy', 'Mona Ahmed', 'Mona Fahmy', 'Youssef Nabil', 'Zaki Mansour',
      'أحمد زكي', 'أسماء عبد الله'],
    'the list is ordered by the normalised name, latin first then arabic');

  is(engine.prefix(index, 'hamza').matches.map((match) => match.person.name),
    ['Hamza Ahmed', 'Hamza Fahmy'], 'a prefix finds the names that start with it');
  is(engine.prefix(index, 'zaki').matches.map((match) => match.person.name),
    ['Zaki Mansour'], 'a prefix at the end of the list is still found');
  is(engine.prefix(index, 'qqq').matches.length, 0, 'a prefix that matches nothing finds nothing');
  is(engine.prefix(index, 'hamza', 1).matches.length, 1, 'the limit is honoured');

  is(engine.anyWord(index, 'ahmed hamza').matches[0].person.name, 'Hamza Ahmed',
    'a word search finds the name saved in the other order');
  is(engine.anyWord(index, 'أسماء').matches.map((match) => match.person.name), ['أسماء عبد الله'],
    'typing a different alef still finds the name');

  const wordSearch = engine.anyWord(index, 'ahmed');
  is(wordSearch.counters.linear, 8, 'reading every name would have cost eight comparisons');
  is(wordSearch.counters.comparisons < 8, true, 'and the search cost fewer');

  is(engine.near(index, 'Hamza Fahmi', 1).matches.some((match) => match.person.name === 'Hamza Fahmy'),
    true, 'the neighbours of a misspelling include the right spelling');

  let refused = false;
  try {
    engine.prefix(index, '   ');
  } catch (problem) {
    refused = true;
  }
  is(refused, true, 'searching for nothing is refused rather than answered');

  /* A list big enough for the point to show: 600 names, and a search that reads the
     middle of it a handful of times. */
  const many = [];
  for (let number = 0; number < 600; number += 1) many.push({ name: 'Person' + number + ' Family' + (number % 25), phone: '', email: '' });
  const big = engine.buildIndex(many);
  const answer = engine.prefix(big, 'person59');
  is(answer.counters.linear, 600, 'six hundred names in the list');
  is(answer.counters.comparisons < 30, true, 'the search took fewer than thirty comparisons');
  is(answer.matches.length > 0, true, 'and it found the names');

  /* The CSV the visitor picks: a name with a comma in it is one name, and the header
     may name its columns in any order. */
  const quoted = engine.peopleFromCsv('phone,name\n0100,"Sayed, Ahmed"\n0101,Mona Fahmy\n');
  is(quoted.length, 2, 'two people were read');
  is(quoted[0].name, 'Sayed, Ahmed', 'a quoted comma stays inside the name');
  is(quoted[1].phone, '0101', 'the header order is respected');
  is(engine.peopleFromCsv('name\n"Hamza ""the builder"" Ahmed"\n')[0].name,
    'Hamza "the builder" Ahmed', 'a doubled quote is one quote');
  is(engine.peopleFromCsv('').length, 0, 'an empty file gives no people');
  is(engine.peopleFromCsv('name\n\n\nMona\n').length, 1, 'blank lines are not people');
  let noNameColumn = false;
  try {
    engine.peopleFromCsv('phone,email\n0100,a@example.test\n');
  } catch (problem) {
    noNameColumn = problem.message === 'no name column';
  }
  is(noNameColumn, true, 'a file with no name column is refused');

  console.log('browser engine: ' + checks + ' checks passed');
}

main().catch((problem) => {
  console.error(problem);
  process.exit(1);
});
