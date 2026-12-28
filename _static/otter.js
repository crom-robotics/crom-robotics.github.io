// Copyright 2026 Intelligent Robotics Lab
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

// What the otter keeps to itself: call on Crom three times.
(function () {
  'use strict';
  var KEY = 'crom-revealed';
  var root = document.documentElement.dataset.content_root || './';
  var there = location.pathname.indexOf('/darkbook/') !== -1;
  var darkIndex = new URL(root + 'darkbook/index.html', location.href);
  var bookIndex = new URL(root + 'book/index.html', location.href);
  var opened = false;

  function revealed() {
    try {
      return localStorage.getItem(KEY) === '1';
    } catch (error) {
      return false;
    }
  }

  function reveal() {
    try {
      localStorage.setItem(KEY, '1');
    } catch (error) {
      // No storage: it stays hidden next time.
    }
  }

  // Once revealed, the other Book is in the index of whoever revealed it, with its chapters.
  function list() {
    var links = document.querySelectorAll('.globaltoc li.toctree-l1 > a, .sy-head-links li.link > a');
    var entries = [];
    for (var i = 0; i < links.length; i++) {
      var source = links[i];
      var header = source.closest('.sy-head-links');
      var isBook = source.pathname === bookIndex.pathname ||
        (source.getAttribute('href') === '#' &&
          source.textContent.trim() === (header ? 'The Book' : 'The Book of CROM'));
      if (!isBook || source.parentNode.parentNode.querySelector('.crom-dark-entry')) {
        continue;
      }
      var item = document.createElement('li');
      item.className = (header ? 'link' : 'toctree-l1') + ' crom-dark-entry' + (there ? ' current' : '');
      var link = document.createElement('a');
      link.className = 'reference internal';
      link.href = darkIndex.href;
      link.textContent = header ? 'Dark Book' : 'The Dark Book of CROM';
      item.appendChild(link);
      source.parentNode.insertAdjacentElement('afterend', item);
      if (!header) {
        entries.push(item);
      }
    }
    if (entries.length) {
      chapters(function (titles) {
        for (var i = 0; i < entries.length; i++) {
          fill(entries[i], titles);
        }
      });
    }
  }

  // The chapters, as its own index lists them: read once per visit.
  function chapters(then) {
    var cacheKey = KEY + '-toc:' + darkIndex.pathname;
    var kept = null;
    try {
      kept = JSON.parse(sessionStorage.getItem(cacheKey));
    } catch (error) {
      kept = null;
    }
    if (kept && kept.length) {
      then(kept);
      return;
    }
    fetch(darkIndex.href).then(function (answer) {
      return answer.ok ? answer.text() : '';
    }).then(function (text) {
      var page = new DOMParser().parseFromString(text, 'text/html');
      var found = page.querySelectorAll('.toctree-wrapper li.toctree-l1 > a');
      var titles = [];
      for (var i = 0; i < found.length; i++) {
        titles.push([found[i].getAttribute('href'), found[i].textContent]);
      }
      try {
        sessionStorage.setItem(cacheKey, JSON.stringify(titles));
      } catch (error) {
        // No storage: read again in the next page.
      }
      then(titles);
    }).catch(function () {
      // Without them the entry alone stays.
    });
  }

  function fill(entry, titles) {
    var here = location.pathname.split('/').pop();
    var inner = document.createElement('ul');
    for (var i = 0; i < titles.length; i++) {
      var item = document.createElement('li');
      var link = document.createElement('a');
      var current = there && titles[i][0] === here;
      item.className = 'toctree-l2' + (current ? ' current' : '');
      link.className = 'reference internal' + (current ? ' current' : '');
      link.href = root + 'darkbook/' + titles[i][0];
      link.textContent = titles[i][1];
      item.appendChild(link);
      inner.appendChild(item);
    }
    entry.appendChild(inner);
    // The arrow the other sections have: open while one of its pages is read.
    var arrow = document.createElement('button');
    arrow.type = 'button';
    arrow.innerHTML = '<i class="i-lucide chevron-right"></i>';
    arrow.setAttribute('aria-label', 'Expand or collapse The Dark Book of CROM');
    arrow.addEventListener('click', function (event) {
      event.preventDefault();
      var open = entry.classList.contains('_expand');
      entry.classList.toggle('_expand', !open);
      entry.classList.toggle('_collapse', open);
    });
    entry.appendChild(arrow);
    entry.classList.add(there ? '_expand' : '_collapse');
    folds();
  }

  // What the reader folded in the index stays folded in the next page (the theme opens
  // every section again in each one). The section being read is always open.
  var FOLDS = 'crom-folds';

  function section(item) {
    var link = item.querySelector(':scope > a');
    return link ? link.pathname.split('/').slice(-2).join('/') : '';
  }

  function kept() {
    try {
      return JSON.parse(sessionStorage.getItem(FOLDS)) || {};
    } catch (error) {
      return {};
    }
  }

  function folds() {
    var state = kept();
    var items = document.querySelectorAll('.globaltoc li._expand, .globaltoc li._collapse');
    for (var i = 0; i < items.length; i++) {
      var folded = state[section(items[i])];
      if (folded === undefined || items[i].classList.contains('current')) {
        continue;
      }
      items[i].classList.toggle('_collapse', folded);
      items[i].classList.toggle('_expand', !folded);
    }
  }

  document.addEventListener('click', function (event) {
    var arrow = event.target.closest ? event.target.closest('.globaltoc li > button') : null;
    if (!arrow) {
      return;
    }
    var item = arrow.parentNode;
    // After the arrow did its work.
    setTimeout(function () {
      var state = kept();
      state[section(item)] = item.classList.contains('_collapse');
      try {
        sessionStorage.setItem(FOLDS, JSON.stringify(state));
      } catch (error) {
        // No storage: folded for this page only.
      }
    }, 0);
  }, true);

  function open() {
    if (opened) {
      return;
    }
    opened = true;
    reveal();
    list();
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      location.assign(darkIndex.href);
      return;
    }
    var veil = document.createElement('div');
    veil.className = 'crom-veil';
    var cover = document.createElement('img');
    cover.src = root + '_static/crom_dark_book.webp';
    cover.alt = '';
    veil.appendChild(cover);
    document.body.appendChild(veil);
    // Two frames, for the transition to start from the hidden state.
    requestAnimationFrame(function () {
      requestAnimationFrame(function () { veil.classList.add('crom-veil-on'); });
    });
    setTimeout(function () { location.assign(darkIndex.href); }, 1800);
  }

  window.addEventListener('load', folds);

  document.addEventListener('DOMContentLoaded', function () {
    folds();
    if (revealed()) {
      list();
    }
    var seal = document.querySelector('.crom-by-crom img');
    if (!seal) {
      return;
    }
    var button = document.createElement('button');
    button.type = 'button';
    button.className = 'crom-seal';
    seal.replaceWith(button);
    button.appendChild(seal);
    var calls = 0;
    button.addEventListener('click', function () {
      calls += 1;
      seal.classList.remove('crom-called');
      void seal.offsetWidth;  // start the flash again
      seal.classList.add('crom-called');
      if (calls === 3) {
        open();
      }
    });
  });
})();
