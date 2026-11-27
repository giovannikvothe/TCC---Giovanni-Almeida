from pathlib import Path
import json,re,subprocess,datetime
base=Path('/opt/wifi-token/staged-kaon-20261120')
log=(base/'physical-20261121.log').read_text(errors='replace')
patterns={
 'access_requests':r'Received Access-Request',
 'access_accepts':r'Sent Access-Accept',
 'access_rejects':r'Sent Access-Reject',
 'access_challenges':r'Sent Access-Challenge',
 'unknown_clients':r'unknown client',
 'tls_errors':r'TLS.*(?:Error|error|fail|Fail)',
 'ready':r'Ready to process requests',
}
counts={k:len(re.findall(v,log)) for k,v in patterns.items()}
print(json.dumps({'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'counts':counts}))
