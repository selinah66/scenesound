"""Regression checks for non-destructive mix rendering and version handoff."""

from dataclasses import replace
from io import BytesIO
import unittest
import wave

import numpy as np

from mvp.soundtrack_editing import (
    AudioSource, RATE, open_track, render_wav, save_edit, version_result,
)


def samples(wav):
    with wave.open(BytesIO(wav), "rb") as audio:
        assert audio.getframerate() == RATE
        return np.frombuffer(audio.readframes(audio.getnframes()), dtype="<i2").reshape(-1, 2)


class SoundtrackEditingTests(unittest.TestCase):
    def setUp(self):
        self.original_pcm = np.full((RATE, 2), 6000, dtype="<i2").tobytes()
        self.source = AudioSource("audio-source", self.original_pcm, "completed-1", "Rain at night")
        self.sources = {self.source.id: self.source}
        self.score = replace(
            open_track(self.source, "Score"), start=0.25, end=0.75,
            fade_in=0.10, fade_out=0.10,
        )
        self.original = replace(open_track(self.source, "Original audio"), volume=50)

    def test_trim_keeps_mix_in_scene_time_and_clip_starts_at_zero(self):
        clip = samples(render_wav([], self.sources, clip=self.score))
        mix = samples(render_wav([self.score], self.sources))

        self.assertEqual(len(clip), RATE // 2)
        self.assertEqual(len(mix), 3 * RATE // 4)
        self.assertFalse(mix[:RATE // 4].any())
        np.testing.assert_array_equal(mix[RATE // 4:], clip)
        self.assertFalse(clip[0].any())
        self.assertFalse(clip[-1].any())
        self.assertGreater(clip[RATE // 4, 0], 5900)
        self.assertEqual(self.source.pcm, self.original_pcm)

    def test_original_audio_gain_mute_and_solo(self):
        mix = samples(render_wav([self.score, self.original], self.sources))
        self.assertAlmostEqual(float(mix[0, 0]), 3000, delta=2)
        self.assertAlmostEqual(float(mix[RATE // 2, 0]), 9000, delta=2)

        muted = render_wav([self.score, replace(self.original, mute=True)], self.sources)
        soloed = render_wav([replace(self.score, solo=True), self.original], self.sources)
        self.assertEqual(muted, soloed)

    def test_saved_recipe_and_export_describe_the_same_snapshot(self):
        tracks = [self.score, self.original]
        edit = save_edit(tracks, self.sources, name="Soft ending", bin_id="quiet")
        tracks[0] = replace(self.score, end=0.5, mute=True)
        result = version_result(edit, "current-project", {"quiet": "Still"})

        self.assertEqual(result["project_id"], "current-project")
        self.assertEqual(result["mood"], "Still")
        self.assertEqual(result["parent_version_id"], "completed-1")
        self.assertEqual(result["edit_settings"]["tracks"][0]["end"], 0.75)
        self.assertEqual(result["data"], render_wav([self.score, self.original], self.sources))
        self.assertNotEqual(result["data"], render_wav(tracks, self.sources))


if __name__ == "__main__":
    unittest.main()
