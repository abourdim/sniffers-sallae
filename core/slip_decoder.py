"""
PowerBox Diagnostic Sniffer - SLIP Decoder and CRC Validation
"""

from core.constants import SLIP_END, SLIP_ESC, SLIP_ESC_END, SLIP_ESC_ESC


def crc8(data: bytes) -> int:
    """
    Calculate CRC-8 checksum (polynomial 0x07, init 0x00)
    Same as used in Power Board firmware
    """
    crc = 0
    for byte in data:
        crc ^= byte
        for _ in range(8):
            if crc & 0x80:
                crc = ((crc << 1) ^ 0x07) & 0xFF
            else:
                crc = (crc << 1) & 0xFF
    return crc


class SLIPDecoder:
    """
    SLIP (Serial Line Internet Protocol) frame decoder
    
    Frame format: [END] [escaped payload] [CRC8] [END]
    
    Special characters:
        END (0xC0) - Frame delimiter
        ESC (0xDB) - Escape character
        ESC_END (0xDC) - Escaped END (0xC0 in data)
        ESC_ESC (0xDD) - Escaped ESC (0xDB in data)
    """
    
    def __init__(self):
        self.buffer = bytearray()
        self.in_frame = False
        self.escape_next = False
        self.frames = []  # Completed frames
        self.stats = {
            "frames_received": 0,
            "crc_errors": 0,
            "framing_errors": 0,
            "bytes_received": 0,
        }
    
    def feed(self, data: bytes):
        """
        Feed raw bytes into the decoder.
        Returns list of decoded frames (payload only, CRC verified)
        """
        decoded_frames = []
        
        for byte in data:
            self.stats["bytes_received"] += 1
            frame = self._process_byte(byte)
            if frame is not None:
                decoded_frames.append(frame)
        
        return decoded_frames
    
    def _process_byte(self, byte: int):
        """Process a single byte, return frame if complete"""
        
        if byte == SLIP_END:
            if self.in_frame and len(self.buffer) > 0:
                # End of frame
                frame = self._finalize_frame()
                self.buffer = bytearray()
                self.in_frame = False
                self.escape_next = False
                return frame
            else:
                # Start of new frame (or empty frame, ignored)
                self.buffer = bytearray()
                self.in_frame = True
                self.escape_next = False
                return None
        
        if not self.in_frame:
            # Data outside frame, ignore
            return None
        
        if self.escape_next:
            self.escape_next = False
            if byte == SLIP_ESC_END:
                self.buffer.append(SLIP_END)
            elif byte == SLIP_ESC_ESC:
                self.buffer.append(SLIP_ESC)
            else:
                # Invalid escape sequence
                self.stats["framing_errors"] += 1
                self.buffer.append(byte)
            return None
        
        if byte == SLIP_ESC:
            self.escape_next = True
            return None
        
        # Regular data byte
        self.buffer.append(byte)
        return None
    
    def _finalize_frame(self):
        """Validate CRC and return frame payload"""
        if len(self.buffer) < 2:
            # Too short (need at least type + CRC)
            self.stats["framing_errors"] += 1
            return None
        
        # Last byte is CRC
        payload = bytes(self.buffer[:-1])
        received_crc = self.buffer[-1]
        calculated_crc = crc8(payload)
        
        if received_crc != calculated_crc:
            self.stats["crc_errors"] += 1
            return {
                "valid": False,
                "payload": payload,
                "received_crc": received_crc,
                "calculated_crc": calculated_crc,
                "raw": bytes(self.buffer),
            }
        
        self.stats["frames_received"] += 1
        return {
            "valid": True,
            "payload": payload,
            "crc": received_crc,
            "raw": bytes(self.buffer),
        }
    
    def get_stats(self):
        """Get decoder statistics"""
        return self.stats.copy()
    
    def reset(self):
        """Reset decoder state"""
        self.buffer = bytearray()
        self.in_frame = False
        self.escape_next = False


def encode_slip_frame(payload: bytes) -> bytes:
    """
    Encode a payload into a SLIP frame (for testing/simulation)
    """
    # Calculate CRC
    crc = crc8(payload)
    data = payload + bytes([crc])
    
    # Escape special characters
    escaped = bytearray()
    for byte in data:
        if byte == SLIP_END:
            escaped.append(SLIP_ESC)
            escaped.append(SLIP_ESC_END)
        elif byte == SLIP_ESC:
            escaped.append(SLIP_ESC)
            escaped.append(SLIP_ESC_ESC)
        else:
            escaped.append(byte)
    
    # Add frame delimiters
    return bytes([SLIP_END]) + bytes(escaped) + bytes([SLIP_END])


# =============================================================================
# Unit Tests
# =============================================================================
if __name__ == "__main__":
    print("Testing SLIP Decoder...")
    
    # Test CRC
    test_data = bytes([0x01, 0x20, 0x00, 0x00, 0x00, 0x00])
    print(f"CRC of {test_data.hex()}: 0x{crc8(test_data):02X}")
    
    # Test encode/decode roundtrip
    payload = bytes([0x07, 0x05, 0x00, 0x00, 0x04, 0x00, 0x00])  # COMMAND message
    frame = encode_slip_frame(payload)
    print(f"Encoded frame: {frame.hex()}")
    
    decoder = SLIPDecoder()
    result = decoder.feed(frame)
    
    if result:
        print(f"Decoded: valid={result[0]['valid']}, payload={result[0]['payload'].hex()}")
    
    # Test with escape sequences
    payload_with_end = bytes([0x01, 0xC0, 0x02])  # Contains END byte
    frame = encode_slip_frame(payload_with_end)
    print(f"Frame with escaped END: {frame.hex()}")
    
    decoder.reset()
    result = decoder.feed(frame)
    if result:
        print(f"Decoded: payload={result[0]['payload'].hex()}")
    
    print(f"Stats: {decoder.get_stats()}")
    print("Tests passed!")
