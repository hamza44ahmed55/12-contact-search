"""The names, the index and the searches, on lists the test builds itself."""

import json
import os
import tempfile
import unittest

from contactsearch import index as indexing, names, search as searching


class NameTests(unittest.TestCase):
    def test_the_alef_forms_are_one_letter(self):
        for written in ("أحمد", "إحمد", "آحمد", "ٱحمد", "احمد"):
            self.assertEqual(names.normalize(written), "احمد")

    def test_the_small_marks_and_the_stretching_line_are_dropped(self):
        self.assertEqual(names.normalize("أَحْمَد"), "احمد")
        self.assertEqual(names.normalize("محـــمد"), "محمد")

    def test_the_letter_forms_people_swap_are_unified(self):
        self.assertEqual(names.normalize("مصطفى"), "مصطفي")
        self.assertEqual(names.normalize("فاطمة"), "فاطمه")
        self.assertEqual(names.normalize("مؤمن"), "مومن")

    def test_latin_names_lose_their_case_and_their_accents(self):
        self.assertEqual(names.normalize("José  AL-Sayed"), "jose al sayed")
        self.assertEqual(names.normalize("Rania"), "rania")

    def test_arabic_digits_become_ordinary_digits(self):
        self.assertEqual(names.normalize("محمد ٢٠٢٤"), "محمد 2024")

    def test_punctuation_and_extra_spaces_do_not_make_a_different_name(self):
        self.assertEqual(names.normalize("  Al   Sayed, "), "al sayed")

    def test_an_underscore_is_punctuation_like_any_other(self):
        self.assertEqual(names.normalize("al_sayed"), "al sayed")

    def test_a_name_of_punctuation_only_is_empty(self):
        self.assertEqual(names.normalize("..."), "")
        self.assertTrue(names.Name.of("!!").is_empty)

    def test_a_name_keeps_its_written_form_and_its_words(self):
        person = names.Name.of("أسماء عبد الله")
        self.assertEqual(person.written, "أسماء عبد الله")
        self.assertEqual(person.key, "اسماء عبد الله")
        self.assertEqual(person.parts, ("اسماء", "عبد", "الله"))

    def test_a_name_that_is_not_text_is_refused(self):
        with self.assertRaises(TypeError):
            names.normalize(42)


class FolderTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = self.folder.name

    def tearDown(self):
        self.folder.cleanup()

    def write(self, name, text, encoding="utf-8"):
        path = os.path.join(self.root, name)
        with open(path, "w", encoding=encoding, newline="") as handle:
            handle.write(text)
        return path


class IndexTests(FolderTest):
    def test_a_header_names_its_columns_and_the_order_does_not_matter(self):
        path = self.write("contacts.csv",
                          "email,name,phone\n"
                          "a@example.test,Hamza Ahmed,0100\n")
        contacts, skipped = indexing.read_contacts(path)
        self.assertEqual(skipped, [])
        self.assertEqual(contacts[0].name, "Hamza Ahmed")
        self.assertEqual(contacts[0].phone, "0100")
        self.assertEqual(contacts[0].email, "a@example.test")

    def test_a_file_with_no_header_is_read_as_name_phone_email(self):
        path = self.write("contacts.csv", "Hamza Ahmed,0100,a@example.test\n")
        contacts, _ = indexing.read_contacts(path)
        self.assertEqual((contacts[0].name, contacts[0].phone, contacts[0].email),
                         ("Hamza Ahmed", "0100", "a@example.test"))

    def test_a_row_without_a_name_is_skipped_and_says_which_line(self):
        path = self.write("contacts.csv", "name,phone\n,0100\nHamza,0101\n")
        contacts, skipped = indexing.read_contacts(path)
        self.assertEqual([contact.name for contact in contacts], ["Hamza"])
        self.assertEqual(skipped, [(2, "the row has no name")])

    def test_blank_lines_are_not_skipped_rows(self):
        path = self.write("contacts.csv", "name\nHamza\n\nMona\n")
        contacts, skipped = indexing.read_contacts(path)
        self.assertEqual(len(contacts), 2)
        self.assertEqual(skipped, [])

    def test_a_file_that_starts_with_a_byte_order_mark_is_still_read(self):
        path = self.write("contacts.csv", "name\nHamza\n", encoding="utf-8-sig")
        contacts, _ = indexing.read_contacts(path)
        self.assertEqual(contacts[0].name, "Hamza")

    def test_a_file_saved_in_the_windows_arabic_encoding_is_still_read(self):
        # What an Arabic contacts export from a Windows program looks like on disk.
        path = os.path.join(self.root, "cp1256.csv")
        with open(path, "wb") as handle:
            handle.write("name,phone\nأحمد زكي,0100\n".encode("cp1256"))
        contacts, skipped = indexing.read_contacts(path)
        self.assertEqual([contact.name for contact in contacts], ["أحمد زكي"])
        self.assertEqual(skipped, [])

    def test_a_file_that_is_not_text_is_refused_in_one_sentence(self):
        path = os.path.join(self.root, "binary.csv")
        with open(path, "wb") as handle:
            handle.write(bytes(range(0, 256)) * 4)
        with self.assertRaises(indexing.ContactError) as caught:
            indexing.read_contacts(path)
        self.assertIn("not text", str(caught.exception))

    def test_a_blank_line_before_the_header_does_not_hide_it(self):
        path = self.write("contacts.csv", "\nname,phone\nHamza,0100\n")
        contacts, skipped = indexing.read_contacts(path)
        self.assertEqual([contact.name for contact in contacts], ["Hamza"])
        self.assertEqual(contacts[0].phone, "0100")
        self.assertEqual(skipped, [])

    def test_a_missing_file_is_refused_in_one_sentence(self):
        with self.assertRaises(indexing.ContactError):
            indexing.read_contacts(os.path.join(self.root, "nope.csv"))

    def test_the_index_is_ordered_by_the_normalised_name(self):
        contacts = [indexing.Contact.of("مصطفى علي"), indexing.Contact.of("Ahmed Zaki"),
                    indexing.Contact.of("أحمد زكي"), indexing.Contact.of("Bilal")]
        index = indexing.build_index(contacts)
        self.assertEqual([c.name for c in index.contacts],
                         ["Ahmed Zaki", "Bilal", "أحمد زكي", "مصطفى علي"])

    def test_two_people_with_the_same_name_both_survive_the_index(self):
        contacts = [indexing.Contact.of("Hamza Ahmed", "0100"), indexing.Contact.of("Hamza Ahmed", "0101")]
        index = indexing.build_index(contacts)
        self.assertEqual(len(index), 2)
        self.assertEqual(len(index.words["hamza"]), 2)

    def test_an_index_written_and_read_back_is_the_same_index(self):
        contacts = [indexing.Contact.of("Hamza Ahmed", "0100", "a@example.test"),
                    indexing.Contact.of("Mona Fahmy", "0101", "b@example.test")]
        index = indexing.build_index(contacts, {"path": "x.csv", "sha256": "abc"})
        path = os.path.join(self.root, "index.json")
        indexing.save_index(index, path)
        back = indexing.load_index(path)
        self.assertEqual([c.name for c in back.contacts], [c.name for c in index.contacts])
        self.assertEqual(back.words, index.words)
        self.assertEqual(back.source["sha256"], "abc")

    def test_a_file_that_is_not_an_index_is_refused(self):
        path = self.write("junk.json", "not an index")
        with self.assertRaises(indexing.ContactError):
            indexing.load_index(path)

    def test_an_index_from_another_version_is_refused(self):
        path = self.write("old.json", json.dumps({"version": 0, "entries": []}))
        with self.assertRaises(indexing.ContactError):
            indexing.load_index(path)

    def test_an_index_with_an_entry_that_is_not_a_contact_is_refused(self):
        path = self.write("bad.json", json.dumps({"version": 1, "entries": [{"phone": "0100"}]}))
        with self.assertRaises(indexing.ContactError):
            indexing.load_index(path)

    def test_an_index_knows_when_the_file_under_it_changed(self):
        path = self.write("contacts.csv", "name\nHamza\n")
        index = indexing.index_from_file(path)
        self.assertIsNone(indexing.stale_reason(index, path))
        self.write("contacts.csv", "name\nHamza\nMona\n")
        self.assertEqual(indexing.stale_reason(index, path), "the file changed since the index was built")


class SearchTests(unittest.TestCase):
    def setUp(self):
        people = ["Hamza Ahmed", "Hamza Fahmy", "Mona Fahmy", "Mona Ahmed",
                  "أحمد زكي", "أسماء عبد الله", "Youssef Nabil", "Zaki Mansour"]
        self.index = indexing.build_index([indexing.Contact.of(name) for name in people])

    def test_a_prefix_finds_the_names_that_start_with_it_in_order(self):
        found = searching.prefix(self.index, "hamza")
        self.assertEqual([c.name for c in found.matches], ["Hamza Ahmed", "Hamza Fahmy"])

    def test_a_prefix_stops_at_the_first_name_that_does_not_match(self):
        found = searching.prefix(self.index, "mona")
        self.assertEqual([c.name for c in found.matches], ["Mona Ahmed", "Mona Fahmy"])

    def test_a_prefix_at_the_very_end_of_the_list_is_still_found(self):
        found = searching.prefix(self.index, "zaki")
        self.assertEqual([c.name for c in found.matches], ["Zaki Mansour"])

    def test_a_prefix_that_matches_nothing_finds_nothing(self):
        self.assertEqual(searching.prefix(self.index, "qqq").matches, [])

    def test_a_prefix_search_honours_the_limit(self):
        self.assertEqual(len(searching.prefix(self.index, "hamza", limit=1).matches), 1)

    def test_searching_for_nothing_is_refused_rather_than_answered(self):
        with self.assertRaises(indexing.ContactError):
            searching.prefix(self.index, "   ")

    def test_a_word_search_finds_a_name_saved_in_the_other_order(self):
        found = searching.any_word(self.index, "ahmed hamza")
        self.assertEqual(found.matches[0].name, "Hamza Ahmed")

    def test_a_word_search_prefers_the_name_that_matches_more_of_the_words(self):
        found = searching.any_word(self.index, "hamza ahmed")
        self.assertEqual(found.matches[0].name, "Hamza Ahmed")
        self.assertEqual(len(found.matches[2:]), 1)   # the rest match one word only

    def test_typing_the_name_with_a_different_alef_finds_it(self):
        found = searching.any_word(self.index, "أسماء")
        self.assertEqual([c.name for c in found.matches], ["أسماء عبد الله"])

    def test_a_word_search_is_a_handful_of_comparisons_not_a_walk(self):
        found = searching.any_word(self.index, "ahmed")
        self.assertLess(found.counters.comparisons, found.counters.linear)
        self.assertEqual(found.counters.linear, len(self.index))

    def test_a_prefix_search_is_a_handful_of_comparisons_not_a_walk(self):
        found = searching.prefix(self.index, "m")
        self.assertLessEqual(found.counters.comparisons, 8)

    def test_the_neighbours_of_a_name_that_is_not_in_the_list_are_returned(self):
        found = searching.near(self.index, "Hamza Fahmi", limit=1)
        self.assertIn("Hamza Fahmy", [contact.name for contact in found.matches])

    def test_a_neighbour_search_on_an_empty_index_returns_nothing(self):
        empty = indexing.build_index([])
        self.assertEqual(searching.near(empty, "Hamza").matches, [])
        self.assertEqual(searching.prefix(empty, "Hamza").matches, [])


if __name__ == "__main__":
    unittest.main()
