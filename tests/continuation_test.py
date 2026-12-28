"""Real FFmpeg integration tests. No network, quota or account required."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from continuation import assemble,probe,run,source,contains_original,still


def synth(file, color='red', size='320x180', rate=24, sound=True, seconds=2):
    args=['-f','lavfi','-i',f'color=c={color}:s={size}:r={rate}:d={seconds}']
    if sound:
        args+=['-f','lavfi','-i',f'sine=frequency=440:duration={seconds}','-c:a','aac']
    run(*args,'-c:v','libx264','-pix_fmt','yuv420p',str(file))
    return file


class Joins(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        self.original=synth(self.folder/'source.mp4')
        self.new=self.folder/'new.mp4'
        self.full=self.folder/'output.mp4'

    def test_native_and_local(self):
        synth(self.new,'blue',seconds=4)
        self.assertTrue(still(self.original,True))
        self.assertTrue(still(self.original,False))
        file,mode,original,total=assemble(self.original,self.new,4,self.full)
        self.assertEqual(mode,'copy')
        self.assertAlmostEqual(total,6,delta=.1)
        self.assertTrue(contains_original(self.original,file,2))
        self.assertTrue(probe(file).audio)
        dest=self.folder/'duplicate.mp4'
        self.assertEqual(assemble(self.original,file,4,dest)[1],'muse')
        self.assertFalse(dest.exists())
        self.assertEqual(assemble(self.original,file,None,dest)[1],'muse')
        self.assertEqual(assemble(self.original,self.new,None,dest)[1],'copy')
        self.assertEqual(assemble(file,self.new,4,dest)[1],'copy')
        self.assertAlmostEqual(probe(dest).duration,10,delta=.12)

    def test_audio_asymmetry(self):
        for first,second in [(True,False),(False,True),(False,False)]:
            synth(self.original,sound=first)
            synth(self.new,'green',sound=second,seconds=4)
            result=assemble(self.original,self.new,4,self.full)
            self.assertAlmostEqual(result[-1],6,delta=.1)
            self.assertEqual(probe(self.full).audio,first or second)

    def test_mixed_size_and_rate(self):
        synth(self.new,'blue',size='180x320',rate=30,seconds=4)
        self.assertEqual(assemble(self.original,self.new,4,self.full)[1],'normalize')
        c=probe(self.full)
        self.assertEqual((c.width,c.height),(320,180))
        self.assertAlmostEqual(c.duration,6,delta=.1)

    def test_color_and_remux(self):
        # Red and this shade of green have nearly identical luma.
        synth(self.new,'0x008200')
        self.assertFalse(contains_original(self.original,self.new,2))
        self.assertAlmostEqual(assemble(self.original,self.new,None,self.full)[-1],4,delta=.1)
        run(*source(self.original),'-c','copy','-metadata','title=copy',str(self.new))
        self.assertNotEqual(self.new.read_bytes(),self.original.read_bytes())
        with self.assertRaisesRegex(ValueError,'只返回了原片'):
            assemble(self.original,self.new,2,self.full)

    def test_small_subject_same_background(self):
        run('-f','lavfi','-i','color=c=red:s=320x180:r=24:d=2',
            '-vf','drawbox=x=150:y=80:w=4:h=6:color=white:t=fill',
            '-c:v','libx264','-pix_fmt','yuv420p',str(self.new))
        for seconds in (2,None):
            self.assertAlmostEqual(assemble(self.original,self.new,seconds,self.full)[-1],4,delta=.1)
        with self.assertRaisesRegex(ValueError,'只返回了原片'):
            assemble(self.original,self.original,None,self.full)

    def test_invalid(self):
        for seconds in [1,6]:
            synth(self.new,'white',seconds=seconds)
            with self.assertRaises(ValueError):assemble(self.original,self.new,4,self.full)
            self.assertFalse(self.full.exists())
        with self.assertRaises(ValueError):assemble(self.original,self.original,2,self.full)
        self.new.write_bytes(b'not a video')
        with self.assertRaises(ValueError):assemble(self.original,self.new,4,self.full)


if __name__=='__main__':
    unittest.main(verbosity=2)
