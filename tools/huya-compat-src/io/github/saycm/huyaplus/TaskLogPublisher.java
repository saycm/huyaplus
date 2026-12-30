package io.github.saycm.huyaplus;

import android.content.Context;
import android.os.Bundle;

import java.util.ArrayList;

/** Copies journal data for display. Task dispatch and deduplication stay in the task engine. */
final class TaskLogPublisher {
    static void publish(Context context, LocalTaskStore store) {
        String scope = store.taskScope();
        ArrayList<Bundle> tasks = store.tasks(scope);
        Bundle taskBatch = new Bundle();
        taskBatch.putParcelableArrayList("tasks", scope.equals(store.taskScope()) ? tasks : new ArrayList<>());
        requireReply(context.getContentResolver().call(TaskLogProvider.URI, "import_tasks", null, taskBatch));
        ArrayList<Bundle> events = store.events();
        for (int start = 0; start < events.size(); start += 50) {
            int end = Math.min(start + 50, events.size());
            Bundle batch = new Bundle();
            batch.putParcelableArrayList("events", new ArrayList<>(events.subList(start, end)));
            requireReply(context.getContentResolver().call(TaskLogProvider.URI, "import", null, batch));
            store.acknowledgeEvents(events.get(end - 1).getLong("id"));
        }
    }

    static void complete(Context context) {
        requireReply(context.getContentResolver().call(TaskLogProvider.URI, "sync_complete", null, null));
    }

    private static void requireReply(Bundle reply) {
        if (reply == null) throw new IllegalStateException("Log provider did not acknowledge synchronization");
    }

    private TaskLogPublisher() {}
}
