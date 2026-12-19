"""One-time React runtime installation from the public npm registry, no Node needed."""
from pathlib import Path
import hashlib, base64, json, tarfile, io
from urllib.request import urlopen

def install():
    dest=Path(__file__).parent/'backend'/'services'
    for name in ['react','react-dom']:
        print('Installing local '+name+' 18.3.1...')
        with urlopen('https://registry.npmjs.org/'+name+'/18.3.1',timeout=60) as resp:
            info=json.load(resp)['dist']
        with urlopen('https://registry.npmjs.org/'+name+'/-/'+name+'-18.3.1.tgz',timeout=90) as resp:
            data=resp.read()
        if 'sha512-'+base64.b64encode(hashlib.sha512(data).digest()).decode()!=info['integrity']:
            raise ValueError('Package checksum mismatch')
        with tarfile.open(fileobj=io.BytesIO(data),mode='r:gz') as t:
            (dest/(name+'.js')).write_bytes(t.extractfile('package/umd/'+name+'.production.min.js').read())
            (dest/(name+'.LICENSE')).write_bytes(t.extractfile('package/LICENSE').read())
    print('React ready.')
if __name__=='__main__':install()
