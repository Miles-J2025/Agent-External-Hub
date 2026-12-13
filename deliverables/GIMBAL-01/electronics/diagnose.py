"""Read-only BaseCam Serial API v1. No settings, calibration or motor commands."""
import argparse
import json
import struct
import time

COMMANDS=(86,23)


def request(code):
    if code not in COMMANDS:
        raise ValueError('Only BOARD_INFO and REALTIME_DATA_3 are allowed')
    return bytes((0x3e,code,0,code,0))


def decode(frame):
    if len(frame)<5 or frame[0]!=0x3e:
        raise ValueError('not a v1 packet')
    cmd,size,check=frame[1:4]
    if check!=(cmd+size)&255 or len(frame)!=size+5:
        raise ValueError('header or length')
    data=frame[4:-1]
    if sum(data)&255!=frame[-1]:
        raise ValueError('payload checksum')
    if cmd==86 and size>=3:
        board,fw=struct.unpack_from('<BH',data)
        return {'board':board/10,'firmware_raw':fw}
    if cmd!=23 or size<63:
        raise ValueError('unexpected response type or payload length')
    def word(n):
        return struct.unpack_from('<H',data,n)[0]
    def angles(n):
        return [round(v*360/16384,4) for v in struct.unpack_from('<hhh',data,n)]
    return dict(serial_errors=word(12),system_error=word(14),sub_error=data[16],
                imu_deg=angles(32),target_deg=angles(44),cycle_us=word(50),
                i2c_errors=word(52),battery_V=word(55)/100,motors_on=bool(data[57]&1),
                imu=data[58],profile=data[59],power=list(data[60:63]))


def query(port,code):
    port.write(request(code))
    deadline=time.monotonic()+2
    while time.monotonic()<deadline:
        if port.read(1)!=b'>': continue
        hdr=port.read(3)
        if len(hdr)!=3 or hdr[2]!=(hdr[0]+hdr[1])&255:
            raise ValueError('invalid header')
        packet=b'>'+hdr+port.read(hdr[1]+1)
        if hdr[0]==code: return decode(packet)
    raise TimeoutError('no response, verify correct USB adapter, baud and v1 support')


def self_test():
    assert request(86)==b'>V\0V\0' and request(23).hex()=='3e17001700'
    def packet(cmd,b): return bytes([62,cmd,len(b),(cmd+len(b))&255])+b+bytes([sum(b)&255])
    info=packet(86,bytes([37,0x8c,0x0a]))
    assert decode(info)=={'board':3.7,'firmware_raw':2700}
    payload=bytearray(63)
    struct.pack_into('<hhh',payload,32,-4096,2048,0)
    struct.pack_into('<H',payload,55,1180)
    payload[57]=1
    payload[60:]=bytes([10,20,40])
    data=packet(23,payload)
    d=decode(data)
    assert d['imu_deg']==[-90,45,0] and d['battery_V']==11.8 and d['motors_on'] and d['power']==[10,20,40]
    for frame in (b'',data[:-1],data[:3]+bytes([0])+data[4:],data[:-1]+bytes([data[-1]^1]),packet(23,b'0')):
        try: decode(frame)
        except ValueError: continue
        raise AssertionError('invalid packet accepted')
    try: request(77)
    except ValueError: pass
    else: raise AssertionError('command whitelist bypass')
    print('PASS synthetic API v1: board, angles, battery, state, power, 5 malformed frames, whitelist')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--port',help='Dedicated SBGC USB serial port. Omit for offline packet tests.')
    cli.add_argument('--baud',type=int,default=115200)
    cli.add_argument('--samples',type=int,default=5,choices=range(1,101),metavar='1..100')
    a=cli.parse_args()
    if not a.port:
        self_test()
    else:
        import serial
        with serial.Serial(a.port,a.baud,timeout=.25,write_timeout=.25) as port:
            print(json.dumps(query(port,86)))
            for _ in range(a.samples):
                print(json.dumps(query(port,23)))
                time.sleep(.2)
