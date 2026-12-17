"""Web Push şifrelemesini (supabase/functions/push/webpush.js) bağımsız olarak doğrular.
JS ile şifreler, Python 'cryptography' ile RFC 8291'e göre çözer; VAPID JWT imzasını kontrol eder.
Çalıştırma: python3 tests/webpush_check.py  → 'WEBPUSH OK'"""
import base64, json, os, shutil, struct, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
try:
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
except ImportError:
    print('WEBPUSH ATLANDI (cryptography yok)'); sys.exit(0)
GEN = r"""
import { encrypt, vapidNew, vapidAuth, b64u } from './webpush.mjs';
const ua = await crypto.subtle.generateKey({ name: 'ECDH', namedCurve: 'P-256' }, true, ['deriveBits']);
const uaPub = b64u(await crypto.subtle.exportKey('raw', ua.publicKey));
const uaPriv = await crypto.subtle.exportKey('jwk', ua.privateKey);
const auth = b64u(crypto.getRandomValues(new Uint8Array(16)));
const sub = { endpoint: 'https://fcm.googleapis.com/fcm/send/abc', keys: { p256dh: uaPub, auth } };
const body = await encrypt(sub, JSON.stringify({ t: 'Zar ğüşİ', b: 'Perception' }));
const key = await vapidNew();
console.log(JSON.stringify({ uaPriv, uaPub, auth, body: b64u(body), hdr: await vapidAuth(sub.endpoint, key, 'https://x.test/'), pub: key.pub }));
"""
d = tempfile.mkdtemp()
shutil.copy(os.path.join(ROOT, 'supabase', 'functions', 'push', 'webpush.js'), os.path.join(d, 'webpush.mjs'))
open(os.path.join(d, 'gen.mjs'), 'w').write(GEN)
o = json.loads(subprocess.run(['node', os.path.join(d, 'gen.mjs')], capture_output=True, text=True, check=True).stdout)
ub = lambda s: base64.urlsafe_b64decode(s + '=' * (-len(s) % 4))
H = lambda salt, ikm, info, l: HKDF(hashes.SHA256(), l, salt, info).derive(ikm)
priv = ec.derive_private_key(int.from_bytes(ub(o['uaPriv']['d']), 'big'), ec.SECP256R1())
uapub, auth, body = ub(o['uaPub']), ub(o['auth']), ub(o['body'])
salt, rs, idl = body[:16], struct.unpack('>I', body[16:20])[0], body[20]
aspub, ct = body[21:21 + idl], body[21 + idl:]
sh = priv.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), aspub))
ikm = H(auth, sh, b'WebPush: info\x00' + uapub + aspub, 32)
pt = AESGCM(H(salt, ikm, b'Content-Encoding: aes128gcm\x00', 16)).decrypt(H(salt, ikm, b'Content-Encoding: nonce\x00', 12), ct, None)
assert rs == 4096 and pt[-1] == 2 and json.loads(pt[:-1].decode()) == {'t': 'Zar ğüşİ', 'b': 'Perception'}
t = o['hdr'].split('t=')[1].split(',')[0]; k = o['hdr'].split('k=')[1]
h, p, sg = t.split('.'); sig = ub(sg)
ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), ub(k)).verify(
    encode_dss_signature(int.from_bytes(sig[:32], 'big'), int.from_bytes(sig[32:], 'big')), (h + '.' + p).encode(), ec.ECDSA(hashes.SHA256()))
assert json.loads(ub(p))['aud'] == 'https://fcm.googleapis.com' and ub(k) == ub(o['pub'])
print('WEBPUSH OK')
