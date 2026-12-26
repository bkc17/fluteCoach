import unittest

from flute_coach.exercises.library import (CATEGORIES, PHRASES, RAGAS, SONGS, WARMUPS,
                                           ExNote, build_library, parse_phrase)


def semis(text):
    return [n.semitone for n in parse_phrase(text)]


class TestParser(unittest.TestCase):
    def test_all_swaras(self):
        self.assertEqual(semis("Sa re Re ga Ga Ma MA Pa dha Dha ni Ni"), list(range(12)))

    def test_octave_marks(self):
        self.assertEqual(semis("Sa' Ni, Pa'' Sa,"), [12, -1, 31, -12])

    def test_durations_and_rests(self):
        notes = parse_phrase("Sa:2 Re:0.5 _:1.5 Ga | Ma")
        self.assertEqual(notes, [ExNote(0, 2.0), ExNote(2, 0.5), ExNote(None, 1.5),
                                 ExNote(4, 1.0), ExNote(5, 1.0)])

    def test_default_beats(self):
        self.assertEqual(parse_phrase("Sa Re", default_beats=2)[1].beats, 2.0)

    def test_bad_input(self):
        for bad in ("Do Re Mi", "Sa:0", "Sa:-1", "Sa:x", "Sa'," , "_'", "sa", "Sa Re:", "  ", "_ _"):
            with self.assertRaises(ValueError, msg=bad):
                parse_phrase(bad)


class TestLibraryContent(unittest.TestCase):
    def setUp(self):
        self.lib = {e.key: e for e in build_library()}

    def test_categories_and_unique_keys(self):
        lib = build_library()
        self.assertEqual(len(lib), len({e.key for e in lib}))
        self.assertEqual(set(e.category for e in lib), set(CATEGORIES))
        # the original warm-ups stay first and in the same order
        self.assertEqual([e.key for e in lib[:5]],
                         ["long_tones", "scale_slow", "scale", "triplets", "arpeggio"])
        self.assertTrue(all(e.category == WARMUPS for e in lib[:5]))

    def test_users_first_melody(self):
        e = self.lib["first_phrase"]
        self.assertEqual(e.category, PHRASES)
        sounded = [n.semitone for n in e.notes if n.semitone is not None]
        # Sa Re Ga Re | Sa Re Ga Ma | Ga Ma Pa Ma | Ga Re Sa
        self.assertEqual(sounded, [0, 2, 4, 2, 0, 2, 4, 5, 4, 5, 7, 5, 4, 2, 0])

    def test_twinkle(self):
        e = self.lib["twinkle"]
        s = [n.semitone for n in e.notes]
        self.assertEqual(s[:14], [0, 0, 7, 7, 9, 9, 7, 5, 5, 4, 4, 2, 2, 0])     # C C G G A A G F F E E D D C
        self.assertEqual(len(s), 42)
        self.assertEqual(e.total_beats, 48)

    def test_mary_and_hot_cross_buns(self):
        self.assertEqual([n.semitone for n in self.lib["mary_lamb"].notes][:7], [4, 2, 0, 2, 4, 4, 4])
        self.assertEqual([n.semitone for n in self.lib["hot_cross_buns"].notes][:6], [4, 2, 0, 4, 2, 0])

    def test_happy_birthday_uses_upper_sa_and_komal_ni(self):
        s = [n.semitone for n in self.lib["happy_birthday"].notes]
        self.assertEqual(s[:6], [0, 0, 2, 0, 5, 4])           # C C D C F E
        self.assertIn(12, s)
        self.assertIn(10, s)                                  # komal Ni
        self.assertEqual(self.lib["happy_birthday"].total_beats, 25)

    def test_ode_to_joy_dotted_rhythm(self):
        e = self.lib["ode_to_joy"]
        beats = [n.beats for n in e.notes]
        self.assertEqual(beats[12:15], [1.5, 0.5, 2.0])
        self.assertEqual([n.semitone for n in e.notes][:4], [4, 4, 5, 7])    # E E F G
        self.assertEqual(e.total_beats, 32)

    def test_ragas(self):
        bh = {n.semitone for n in self.lib["bhupali"].notes if n.semitone is not None}
        self.assertEqual(bh, {0, 2, 4, 7, 9, 12})             # Sa Re Ga Pa Dha Sa'
        ya = {n.semitone for n in self.lib["yaman"].notes if n.semitone is not None}
        self.assertEqual(ya, {-1, 0, 2, 4, 6, 7, 9, 11, 12})  # tivra Ma (6), no shuddha Ma (5)
        self.assertEqual(self.lib["yaman"].category, RAGAS)

    def test_raghupati_structure(self):
        e = self.lib["raghupati"]
        self.assertEqual(e.category, SONGS)
        self.assertEqual([n.semitone for n in e.notes][:9], [0, 2, 4, 5, 7, 7, 5, 4, 2])

    def test_every_exercise_has_text(self):
        for e in self.lib.values():
            self.assertTrue(e.title and e.description)
            self.assertTrue(any(n.semitone is not None for n in e.notes))


if __name__ == "__main__":
    unittest.main()
