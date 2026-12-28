# Novig API keys on the box

**You don't need a key to read lines.** `python3 novig/read_lines.py` reads Novig's public catalog by default. A key is only needed for `--signed` reads and for the Paper trader.

Keys never go in git or in chat. `nhl-sog/data/secrets/` is git-ignored.

## Production key (optional; for `read_lines.py --signed`)
1. On the box, open **novig.com** in a browser and sign in.
2. Go to **Profile → Settings → Novig API**.
3. Press **Create Key**, name it `box-reader`, then press **Confirm Key Creation**.
4. The browser downloads `novig-api-key-box-reader.pem` and shows the private key once. Copy the **key ID** shown beside it.
5. Press **I've saved my key** only after the file is saved.
6. Move the key into place and save the key ID (from `nhl-sog/`):
   ```
   mv ~/Downloads/novig-api-key-box-reader.pem data/secrets/novig_prod_mgmt.pem
   echo "PASTE-THE-KEY-ID-HERE" > data/secrets/novig_prod_mgmt_key_id
   chmod 600 data/secrets/novig_prod_mgmt.pem data/secrets/novig_prod_mgmt_key_id
   ```
7. Install the one extra library if it's missing: `pip install cryptography`. Add `--break-system-packages` if pip refuses.
8. Test: `python3 novig/read_lines.py --signed --probe`

This is a **management** key. It can read the account and move money between your own subaccounts, but it can't place orders. `read_lines.py` sends only GET requests.

Novig allows one live management key per account. The Paper trader later uses a separate key made on **paper.novig.com**, saved as `data/secrets/novig_paper_mgmt.pem` and `novig_paper_mgmt_key_id`.

## If something goes wrong
- **401:** the key ID doesn't match the .pem, or the box clock is off by more than 30 seconds.
- **451 or 423:** a location or account block. Run it from home.
- **Lost the .pem:** revoke the key with the × on the same Novig page and make a new one.
