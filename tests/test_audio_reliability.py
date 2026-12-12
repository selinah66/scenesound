"""Real local FFmpeg checks plus offline Web Audio PCM/catalogue checks."""
from array import array
from hashlib import sha256
from io import BytesIO
from math import sqrt
from pathlib import Path
import json
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import wave

from media_audio import AudioError, normalise_audio, cached_audio
from audio_catalog import audio_records, choose_audio

ROOT = Path(__file__).resolve().parents[1]


def rms(data):
    with wave.open(BytesIO(data), 'rb') as wav:
        values = array('h', wav.readframes(wav.getnframes()))
    return sqrt(sum(x*x for x in values)/len(values))/32768


@unittest.skipUnless(shutil.which('ffmpeg'), 'requires local FFmpeg')
class AudioConversionTests(unittest.TestCase):
    def test_existing_mp3_and_aac_become_complete_audible_pcm(self):
        for filename in ['scenesound_generated.mp3', 'demo_audio_A.m4a', 'demo_audio_B.m4a']:
            with self.subTest(filename=filename):
                data = normalise_audio((ROOT/'examples'/filename).read_bytes())
                with wave.open(BytesIO(data), 'rb') as wav:
                    self.assertEqual((wav.getnchannels(),wav.getsampwidth(),wav.getframerate()),(2,2,44100))
                    self.assertGreater(wav.getnframes(),44100)
                    self.assertLessEqual(wav.getnframes(),30*44100)
                    self.assertEqual(len(wav.readframes(wav.getnframes())),wav.getnframes()*4)
                self.assertGreater(rms(data),.001)

    def test_home_example_contains_audible_audio(self):
        decoded = subprocess.run(['ffmpeg','-loglevel','error','-i',str(ROOT/'static/home-demo.mp4'),
                                  '-vn','-ac','1','-ar','44100','-f','s16le','pipe:1'],capture_output=True,check=True,timeout=30)
        values = array('h',decoded.stdout)
        self.assertTrue(values)
        self.assertGreater(sqrt(sum(x*x for x in values)/len(values))/32768,.001)

    def test_editor_has_self_contained_decodable_source(self):
        from test_studio_pages import FakeStreamlit, load_editor
        from unittest.mock import Mock
        editor = load_editor(FakeStreamlit(),Mock(),Mock())
        record = {'data':(ROOT/'examples/demo_audio_A.m4a').read_bytes(),'filename':'take.m4a','mime':'audio/mp4'}
        result = editor._record({'id':'project'},record,0,seed=True,state={})
        self.assertTrue(result['url'].startswith('data:audio/wav;base64,'))
        self.assertNotIn('/media/',result['url'])

    @unittest.skipUnless(shutil.which('node'), 'requires Node for PCM decoder check')
    def test_javascript_pcm_decoder_does_not_require_native_aac_support(self):
        data = normalise_audio((ROOT/'examples/demo_audio_A.m4a').read_bytes())
        with tempfile.TemporaryDirectory() as d:
            wav = Path(d)/'input.wav';wav.write_bytes(data)
            code = r'''
const fs=require('fs'),vm=require('vm');
class Audio { createBuffer(channels,length,rate){const data=Array.from({length:channels},()=>new Float32Array(length));return {
 numberOfChannels:channels,length,sampleRate:rate,duration:length/rate,getChannelData:i=>data[i]};}
 decodeAudioData(){throw new Error('native AAC intentionally unavailable');}}
const context={window:{AudioContext:Audio},DataView,Uint8Array,Float32Array,Blob,console};
vm.runInNewContext(fs.readFileSync(process.argv[1],'utf8'),context);
const raw=fs.readFileSync(process.argv[2]);
context.window.WorkspaceAudio.decode(raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.byteLength),30).then(buffer=>{
 const samples=buffer.getChannelData(0);let sum=0;for(const n of samples)sum+=n*n;
 if(buffer.numberOfChannels!==2||Math.sqrt(sum/samples.length)<.001)throw new Error('invalid/silent decode');
 console.log(JSON.stringify({channels:buffer.numberOfChannels,seconds:buffer.duration,rms:Math.sqrt(sum/samples.length)}));
}).catch(e=>{console.error(e.message);process.exitCode=1;});
'''
            result = subprocess.run(['node','-e',code,str(ROOT/'editing_workspace/frontend/audio.js'),str(wav)],
                                    capture_output=True,text=True,timeout=20,check=True)
            self.assertEqual(json.loads(result.stdout)['channels'],2)

    def test_video_preview_stream_copies_h264_and_transcodes_non_h264_fallback(self):
        from scene_preview import create_preview, probe_video_metadata
        video = (ROOT/'examples/demo_video.mp4').read_bytes()
        audio = (ROOT/'examples/scenesound_generated.mp3').read_bytes()
        combined = create_preview(video, audio, 2.0, fade_out=0.5)
        info = probe_video_metadata(combined)
        self.assertTrue(info['has_audio'])
        self.assertAlmostEqual(info['duration'], 2.0, delta=0.15)
        with tempfile.TemporaryDirectory() as d:
            odd_clip = Path(d)/'odd.mp4'
            subprocess.run(
                ['ffmpeg','-loglevel','error','-y','-f','lavfi','-i','color=c=black:s=65x65:d=1.5',
                 '-c:v','mpeg4','-f','mp4',str(odd_clip)],
                check=True,timeout=20,
            )
            transcoded = create_preview(odd_clip.read_bytes(), audio, 1.0)
            fallback_info = probe_video_metadata(transcoded)
            self.assertTrue(fallback_info['has_audio'])
            self.assertAlmostEqual(fallback_info['duration'], 1.0, delta=0.15)


class AudioStateTests(unittest.TestCase):
    def test_invalid_html_and_empty_audio_have_clear_errors(self):
        for data in [b'',b'<html>expired link</html>',b'{"error":"unavailable"}']:
            with self.subTest(data=data),self.assertRaises(AudioError):normalise_audio(data)

    def test_playback_cache_is_per_session_and_reuses_conversion(self):
        first,second={},{}
        with patch('media_audio.normalise_audio',return_value=b'WAV') as convert:
            self.assertEqual(cached_audio(first,b'audio'),b'WAV')
            cached_audio(first,b'audio')
            self.assertEqual(convert.call_count,1)
            cached_audio(second,b'audio')
            self.assertEqual(convert.call_count,2)

    def test_catalogue_excludes_other_project_and_keeps_selected_mix(self):
        session={'audio_result':{'data':b'one','filename':'original.mp3'},
                 'opened_saved_media':{'data':b'private','kind':'audio','project_id':'other'}}
        choose_audio(session,{'data':b'edited','filename':'edit.wav'},'project')
        records=audio_records(session,'project')
        self.assertEqual(next(iter(records.values()))['filename'],'edit.wav')
        self.assertEqual(len(records),2)
        self.assertNotIn(b'private',[r['data'] for r in records.values()])


if __name__ == '__main__':unittest.main()
