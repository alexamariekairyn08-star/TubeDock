"""Offline tests of native AV1 MP4 and VideoToolbox compatibility paths."""
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
import sys
sys.path.insert(0, str(Path("host").resolve()))
import engine as e

def ffmpeg(*args):
    return subprocess.check_output([e.BIN+"ffmpeg","-hide_banner","-v","error","-y",*map(str,args)])

def packet_hash(path):
    return ffmpeg("-i",path,"-map","0:v:0","-c","copy","-f","hash","-hash","sha256","-").strip()

class SmartMP4(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.video = cls.root/"video.mp4"
        cls.audio = cls.root/"audio.m4a"
        cls.opus = cls.root/"audio.webm"
        ffmpeg("-f","lavfi","-i","testsrc2=size=1280x720:rate=24:duration=3","-c:v","libsvtav1","-preset","12",cls.video)
        ffmpeg("-f","lavfi","-i","anullsrc=cl=stereo:r=48000","-t","3","-c:a","aac",cls.audio)
        ffmpeg("-f","lavfi","-i","anullsrc=cl=stereo:r=48000","-t","3","-c:a","libopus",cls.opus)
    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()
    def render(self, name, audio, **kwargs):
        inputs={"v":(self.video,{"lang":"und","name":""}),"a":(audio,{"lang":"en","name":""})}
        events=[]
        def emit(status, value):
            events.append((status,value))
        emit.controlled=True
        start=time.monotonic()
        output,label=e.render(inputs,("v",["a"]),"smart",self.root/name,3,emit,lambda:None,**kwargs)
        print(name, label, round(time.monotonic()-start,3),"seconds")
        return output,label,events
    @unittest.skipUnless(e.supports_av1_mp4(),"AV1 native playback not supported on this machine")
    def test_av1_aac_copy(self):
        out,label,events=self.render("copy",self.audio)
        self.assertEqual(e.probe(out)["video"][0]["codec_name"],"av1")
        self.assertEqual(e.probe(out)["audio"][0]["codec_name"],"aac")
        self.assertEqual(packet_hash(out),packet_hash(self.video))
        self.assertEqual(label,"无损封装")
    @unittest.skipUnless(e.supports_av1_mp4(),"AV1 native playback not supported on this machine")
    def test_opus_only_transcodes_audio(self):
        out,label,events=self.render("audio",self.opus)
        self.assertEqual(e.probe(out)["video"][0]["codec_name"],"av1")
        self.assertEqual(e.probe(out)["audio"][0]["codec_name"],"aac")
        self.assertEqual(packet_hash(out),packet_hash(self.video))
        self.assertEqual(label,"aac")
    def test_unsupported_mac_uses_hevc(self):
        with patch.object(e,"supports_av1_mp4",return_value=False):
            out,label,events=self.render("compat",self.audio)
        self.assertEqual(e.probe(out)["video"][0]["codec_name"],"hevc")
        self.assertEqual(e.probe(out)["audio"][0]["codec_name"],"aac")
        self.assertTrue(any(value is not None and 0 < value <= 0.99 for _,value in events),events)
    def test_exact_clip_still_encodes(self):
        out,label,events=self.render("clip",self.audio,clip=(0.5,2.5))
        self.assertEqual(e.probe(out)["video"][0]["codec_name"],"hevc")
        self.assertAlmostEqual(e.probe(out)["duration"],2,delta=0.15)

if __name__=="__main__":
    unittest.main(verbosity=2)
