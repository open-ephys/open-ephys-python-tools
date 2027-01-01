import os
import pandas
import pytest
from open_ephys.analysis.formats import OpenEphysRecording
from open_ephys.analysis.formats.OpenEphysRecording import (
    OpenEphysContinuous,
    OpenEphysSpikes,
)
from open_ephys.analysis.recording import (
    ContinuousMetadata,
    RecordingFormat,
    SpikeMetadata,
)

# filepath: c:\Code\open-ephys\open-ephys-python-tools\tests\test_openephys_format.py
import open_ephys.analysis as oe

PLUGIN_GUI_VERSION = "v0.6.7"


@pytest.fixture
def openephys_file_path():
    return os.path.join(
        os.path.dirname(__file__), "data", f"{PLUGIN_GUI_VERSION}_OpenEphys"
    )


@pytest.fixture
def openephys_recording_correct_continuous_metadata():
    return ContinuousMetadata(
        source_node_id=100,
        source_node_name="File Reader",
        stream_name="example_data",
        sample_rate=40000.0,
        num_channels=16,
        channel_names=[f"CH{i}" for i in range(1, 17)],
        bit_volts=[0.05000000074505806] * 16,
    )


@pytest.fixture
def openephys_recording_correct_spike_metadata():
    return SpikeMetadata(
        name="Stereotrode 1",
        stream_name="example_data",
        sample_rate=40000.0,
        num_channels=2,
    )


@pytest.fixture
def openephys_session(openephys_file_path: str):
    return oe.Session(openephys_file_path)


@pytest.fixture
def recording_with_continuous_data(openephys_session: oe.Session):
    # Assuming the first record node has continuous data for testing
    return openephys_session.recordnodes[0].recordings[0]


@pytest.fixture
def openephys_recording_with_spike_data(openephys_session: oe.Session):
    # Assuming the second record node has spike data for testing
    return openephys_session.recordnodes[1].recordings[0]


def test_open_session(openephys_file_path: str):
    session = oe.Session(openephys_file_path)
    assert session.directory == openephys_file_path
    assert session.recordnodes is not None
    assert len(session.recordnodes) > 0
    assert all(isinstance(node, oe.RecordNode) for node in session.recordnodes)
    assert all(
        [node.format == RecordingFormat.openephys for node in session.recordnodes]
    )


def test_continuous_data(
    recording_with_continuous_data: OpenEphysRecording,
    openephys_recording_correct_continuous_metadata: ContinuousMetadata,
):
    cont: OpenEphysContinuous = recording_with_continuous_data.continuous[0]
    assert cont.name == "example-data"
    nChannels = 16
    nSamples = 133120
    assert cont.samples.shape == (nSamples, nChannels)
    assert cont.metadata == openephys_recording_correct_continuous_metadata


def test_spike_data(
    openephys_recording_with_spike_data: OpenEphysRecording,
    openephys_recording_correct_spike_metadata: SpikeMetadata,
):
    assert openephys_recording_with_spike_data.spikes is not None
    nChannels = 2
    nSamplesPerWaveForm = 40
    
    assert len(openephys_recording_with_spike_data.spikes) > 0

    spike: OpenEphysSpikes = openephys_recording_with_spike_data.spikes[0]
    nSpikes = spike.sample_numbers.shape[0]
    assert spike.waveforms.shape == (nSpikes, nChannels, nSamplesPerWaveForm)
    assert spike.metadata == openephys_recording_correct_spike_metadata


def test_messages(openephys_recording_with_spike_data: OpenEphysRecording):
    assert openephys_recording_with_spike_data.messages is not None
    messages = openephys_recording_with_spike_data.messages
    assert len(messages) > 0
    assert isinstance(messages, pandas.DataFrame)

    # OpenEphys messsages  have only two columns
    expected_columns = ["timestamp", "message"]
    assert list(messages.columns) == expected_columns
    nMessages = 16
    assert len(messages) == nMessages


def test_events(openephys_recording_with_spike_data: OpenEphysRecording):
    assert openephys_recording_with_spike_data.events is not None
    events = openephys_recording_with_spike_data.events
    assert len(events) > 0
    assert isinstance(events, pandas.DataFrame)

    # openEphys events have only six columns
    expected_columns = [
        "line",
        "sample_number",
        "processor_id",
        "stream_index",
        "stream_name",
        "state",
    ]
    assert list(events.columns) == expected_columns
    assert len(events) == 128


@pytest.mark.parametrize("n_experiments", [3, 12])
def test_detect_recordings_preserves_experiment_order(tmp_path, n_experiments):
    # The first experiment uses an unnumbered XML file; subsequent experiments
    # use numeric suffixes. Distinct recording counts catch metadata mixups.
    expected = []
    for experiment_number in range(1, n_experiments + 1):
        suffix = "" if experiment_number == 1 else f"_{experiment_number}"
        filename = f"structure{suffix}.openephys"
        n_recordings = experiment_number
        xml = "<EXPERIMENT>" + "<RECORDING/>" * n_recordings + "</EXPERIMENT>"
        (tmp_path / filename).write_text(xml)
        expected.extend(
            (experiment_number - 1, recording_index, filename)
            for recording_index in range(n_recordings)
        )

    recordings = OpenEphysRecording.detect_recordings(str(tmp_path))
    assert [
        (
            rec.experiment_index,
            rec.recording_index,
            os.path.basename(rec.experiment_info),
        )
        for rec in recordings
    ] == expected
