"""Le silence final est retiré avant Whisper, sans toucher à la parole. Lancer : python tests/silence.py"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))
from transcription_engine import sans_silence_final  # noqa: E402

voix = np.full(32000, .1, np.float32)
muet = np.zeros(16000 * 7, np.float32)
souffle = np.full(16000 * 7, .0005, np.float32)          # silence d'un fichier compressé
faible = np.full(16000 * 7, .01, np.float32)             # voix lointaine : à garder

assert len(sans_silence_final(np.concatenate([voix, muet]))) == 32000 + 4800
assert len(sans_silence_final(np.concatenate([voix, souffle]))) == 32000 + 4800
assert len(sans_silence_final(np.concatenate([voix, muet, voix]))) == len(voix) * 2 + len(muet)
assert len(sans_silence_final(np.concatenate([voix, faible]))) == len(voix) + len(faible)
assert len(sans_silence_final(voix)) == len(voix)
assert len(sans_silence_final(np.concatenate([voix, muet[:16000]]))) == len(voix) + 16000     # 1 s : inchangé
assert len(sans_silence_final(voix[:100])) == 100
assert len(sans_silence_final(muet)) == 0 and len(sans_silence_final(muet[:0])) == 0
print("ok      silence final")
