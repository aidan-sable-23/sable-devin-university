/**
 * Licensed to the Apache Software Foundation (ASF) under one
 * or more contributor license agreements. See the NOTICE file
 * distributed with this work for additional information
 * regarding copyright ownership. The ASF licenses this file
 * to you under the Apache License, Version 2.0 (the
 * "License"); you may not use this file except in compliance
 * with the License. You may obtain a copy of the License at
 *
 * http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing,
 * software distributed under the License is distributed on an
 * "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
 * KIND, either express or implied. See the License for the
 * specific language governing permissions and limitations
 * under the License.
 */
package org.apache.fineract.infrastructure.jobs.service;

import java.util.List;
import java.util.concurrent.AbstractExecutorService;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

/**
 * Runs every task on its own virtual thread, with at most <code>maxConcurrency</code> tasks running at the same time.
 * The limit takes the place of the size of a fixed thread pool, so a job never uses more database connections than its
 * "thread-pool-size" parameter allows.
 */
public final class BoundedVirtualThreadExecutor extends AbstractExecutorService {

    private final ExecutorService delegate;
    private final Semaphore permits;

    public BoundedVirtualThreadExecutor(final String threadNamePrefix, final int maxConcurrency) {
        if (maxConcurrency <= 0) {
            // same contract as Executors.newFixedThreadPool
            throw new IllegalArgumentException("maxConcurrency must be greater than 0");
        }
        this.delegate = Executors.newThreadPerTaskExecutor(Thread.ofVirtual().name(threadNamePrefix, 0).factory());
        this.permits = new Semaphore(maxConcurrency);
    }

    @Override
    public void execute(final Runnable command) {
        this.delegate.execute(() -> {
            try {
                this.permits.acquire();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                if (command instanceof Future<?> future) {
                    future.cancel(false);
                }
                return;
            }
            try {
                command.run();
            } finally {
                this.permits.release();
            }
        });
    }

    @Override
    public void shutdown() {
        this.delegate.shutdown();
    }

    @Override
    public List<Runnable> shutdownNow() {
        return this.delegate.shutdownNow();
    }

    @Override
    public boolean isShutdown() {
        return this.delegate.isShutdown();
    }

    @Override
    public boolean isTerminated() {
        return this.delegate.isTerminated();
    }

    @Override
    public boolean awaitTermination(final long timeout, final TimeUnit unit) throws InterruptedException {
        return this.delegate.awaitTermination(timeout, unit);
    }
}
