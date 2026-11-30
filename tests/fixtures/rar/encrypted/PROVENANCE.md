# Encrypted RAR fixtures (known password)

Source: the test suite of **rarfile** (https://github.com/markokr/rarfile), ISC licence
(`COPYING.rarfile`, copied from the same commit). Files are unmodified copies of
`test/files/<name>` at commit `d2f7df6fc843dae356fd6b0a85971dc36fd6e757` (retrieved 2026-11-30).

**Password: `password`.** Documented by rarfile's own tests (`test/test_api.py`, e.g.
`rf.read("stest1.txt", "password")`). Independently confirmed with official 7-Zip 26.06 for Windows:
`7z t -ppassword <file>` reports "Everything is Ok" (CRC/BLAKE2 checked), and the decrypted members
have the SHA-256 values below.

| File | Format | Encryption | SHA-256 of the archive | Members (SHA-256 of decrypted content) |
|---|---|---|---|---|
| rar5-psw.rar | RAR5 | file data | b6840e95152a1c3b5acd736dc34f988509866f04158b67da1b5a29e166a31355 | stest1.txt, stest2.txt: 2048 B each, 2eaebb4c18cdef7f20089f8a2fa3475bc59c2a193f66e2f1513609a4bef13e22 |
| rar5-hpsw.rar | RAR5 | data + headers | 9aff93dfd85b1e44daeef233105831999a2076299997b7790e1cf1fd557a4457 | same as above |
| rar5-psw-blake.rar | RAR5 (BLAKE2 checksums) | file data | 6f6914979dfdc56b323f362f8fbead9ab70105b5f8590b7d3a6fa3a7cdd9540c | same as above |
| rar3-comment-psw.rar | RAR 3.x | file data | ffb9b41571ac4d56ebf9a5ce5323740ea6150d66823b66abf7566f8dd2639803 | file1.txt, file2.txt: empty (e3b0c442…) |
| rar3-comment-hpsw.rar | RAR 3.x | data + headers | 29c61403d1e7cec0b15eb7e33cfa217cebd56bf1a4a78a2642715eca474350b2 | file1.txt, file2.txt: empty |

Limitation: rarfile's RAR 3.x encrypted fixtures contain only empty files, so RAR 3.x *data*
decryption of non-empty content is covered by a one-off run recorded in
`docs/release/ADDITIONAL_VERIFICATION_REPORT.md` (SharpCompress fixtures, not committed because
they contain a Windows .exe test file).
