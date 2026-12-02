package io.github.saycm.huyaplus;

final class P2pReadout {
    private long initialBytes = -1;
    private long previousBytes = -1;
    private long previousTime = -1;
    private double rate = Double.NaN;

    void sample(long bytes, long elapsedMillis) {
        if (bytes < 0 || previousBytes < 0 || bytes < previousBytes) {
            resetWindow(bytes, elapsedMillis);
            return;
        }
        if (elapsedMillis <= previousTime) return;
        rate = (bytes - previousBytes) * 1000.0 / (elapsedMillis - previousTime);
        previousBytes = bytes;
        previousTime = elapsedMillis;
    }

    void resetWindow(long bytes, long elapsedMillis) {
        initialBytes = bytes;
        previousBytes = bytes;
        previousTime = elapsedMillis;
        rate = Double.NaN;
    }

    double bytesPerSecond() { return rate; }
    long bytesSinceReset() { return previousBytes < 0 ? -1 : previousBytes - initialBytes; }
}
